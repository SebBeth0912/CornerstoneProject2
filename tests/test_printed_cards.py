import os
import io
import tempfile
import unittest
from unittest.mock import Mock, patch

from card_registry import CARD_DECK, load_cards, register_cards
from game import Game
import interface


class UI:
    def __init__(self, keys):
        self.keys = iter(keys)
        self.screens = []

    def read(self):
        return next(self.keys)

    def read_event(self, reader):
        return self.read()

    def show(self, *lines):
        self.screens.append(lines)
        assert len(lines) <= 4
        assert all(len(line) <= 20 for line in lines), lines


class PrintedCardTests(unittest.TestCase):
    def game(self, cards=None, rolls=(50, 50, 50, 50)):
        game = Game(cards=cards or {})
        for uid in 'ABC':
            game.add_player(uid)
        with patch('events.random.randint', side_effect=rolls):
            game.start_round({'hint': ['Test', '', '', ''], 'chances': [100, 0, 45, 55]})
        game.begin_betting()
        return game

    def finish(self, game):
        for player in game.players:
            if not sum(player.bets):
                game.set_bet(player.rfid, 0, game.minimum_bet(player.rfid))
            self.assertTrue(game.submit_bets(player.rfid))
        self.assertTrue(game.resolve_round())

    def test_double_down_gain_loss_insurance_and_reset(self):
        game = self.game()
        game.use_powerup('A', 'DOUBLE_DOWN')
        game.use_powerup('B', 'DOUBLE_DOWN')
        game.use_powerup('B', 'LOSS_INSURANCE')
        game.set_bet('A', 0, 100)
        game.set_bet('B', 1, 101)
        game.use_powerup('C', 'LOSS_INSURANCE')
        game.set_bet('C', 1, 101)
        self.finish(game)
        self.assertEqual([p.balance for p in game.players], [1200, 899, 950])
        game.start_round()
        self.assertTrue(all(not p.double_down and not p.loss_insurance for p in game.players))

    def test_double_down_bankruptcy(self):
        game = self.game()
        game.use_powerup('A', 'DOUBLE_DOWN')
        game.set_bet('A', 1, 1000)
        self.finish(game)
        self.assertEqual(game.players[0].balance, 0)
        self.assertFalse(game.players[0].alive)

    def test_raise_stakes_caps_and_does_not_stack(self):
        game = self.game({'R': 'RAISE_THE_STAKES'})
        game.players[0].balance = 150
        self.assertTrue(game.use_powerup('A', 'R'))
        self.assertEqual(game.minimum_bet('A'), 150)
        self.assertFalse(game.use_powerup('A', 'RAISE_THE_STAKES'))
        game.set_bet('A', 0, 149)
        self.assertFalse(game.submit_bets('A'))
        game.set_bet('A', 0, 150)
        self.assertTrue(game.submit_bets('A'))

    def test_buyout_uses_net_profit_after_modifiers_and_settles_together(self):
        game = self.game({'X': 'BUYOUT', 'Y': 'BUYOUT'})
        self.assertFalse(game.use_powerup('A', 'X', recipient_rfid='A'))
        self.assertFalse(game.use_powerup('A', 'X', recipient_rfid='missing'))
        self.assertNotIn('X', game.used_cards)
        game.set_bet('A', 0, 200)
        game.set_bet('A', 1, 100)
        game.use_powerup('A', 'DOUBLE_DOWN')
        self.assertTrue(game.use_powerup('A', 'X', recipient_rfid='B'))
        self.assertTrue(game.use_powerup('A', 'Y', recipient_rfid='C'))
        self.finish(game)
        self.assertEqual([p.balance for p in game.players], [1100, 1150, 1150])
        self.assertEqual(sum(p.balance for p in game.players), 3400)
        game.start_round()
        self.assertEqual(game.buyouts, [])
        self.assertFalse(game.use_powerup('A', 'X', recipient_rfid='B'))

    def test_buyout_no_profit_no_transfer(self):
        game = self.game()
        game.set_bet('A', 0, 100)
        game.set_bet('A', 1, 200)
        game.use_powerup('A', 'BUYOUT', recipient_rfid='B')
        self.finish(game)
        self.assertEqual([p.balance for p in game.players], [900, 1100, 1100])

    def test_bonus_preserves_information_and_hidden_results(self):
        game = self.game({'I': 'INSIDE_INFORMATION', 'O': 'ODDS_MANIPULATION'})
        self.assertIsNone(game.match_results())
        self.assertTrue(game.use_powerup('A', 'I'))
        self.assertEqual(game.players[0].inside_information, [1, 2])
        self.assertFalse(game.use_powerup('A', 'O', market=4))
        self.assertNotIn('O', game.used_cards)
        with patch('events.random.randint', side_effect=AssertionError('Must not reroll')):
            self.assertTrue(game.use_powerup('A', 'O', market=2))
            self.finish(game)
        self.assertEqual(game.match_results(), [True, False, False, True])
        self.assertEqual(game.event['chances'], [100, 0, 45, 55])

    def test_bonus_applies_to_every_winning_bet_and_stacks_then_resets(self):
        game = self.game({'X': 'ODDS_MANIPULATION', 'Y': 'ODDS_MANIPULATION'})
        game.set_bet('A', 0, 100)
        game.set_bet('B', 0, 255)
        game.set_bet('C', 1, 100)
        game.submit_bets('B')  # Bonus also reaches players who already submitted.
        self.assertTrue(game.use_powerup('A', 'X', market=0))
        self.assertTrue(game.use_powerup('A', 'Y', market=0))
        self.assertEqual(game.market_bonuses, [20, 0, 0, 0])
        game.submit_bets('A')
        game.submit_bets('C')
        self.assertTrue(game.resolve_round())
        self.assertEqual([p.balance for p in game.players], [1120, 1306, 900])
        game.start_round()
        self.assertEqual(game.market_bonuses, [0, 0, 0, 0])

    def test_single_bonus_net_profit_double_down_and_buyout(self):
        game = self.game()
        game.set_bet('A', 0, 200)
        game.set_bet('A', 1, 100)
        game.use_powerup('A', 'ODDS_MANIPULATION', market=0)
        game.use_powerup('A', 'DOUBLE_DOWN')
        game.use_powerup('A', 'BUYOUT', recipient_rfid='B')
        self.finish(game)
        # A: (220 - 100) * 2 = 240, minus 60 Buyout. B/C also get bonus.
        self.assertEqual([p.balance for p in game.players], [1180, 1170, 1110])

    def test_bonus_never_reduces_a_losing_bet_and_rounds_down(self):
        game = self.game()
        game.set_bet('A', 0, 101)
        game.set_bet('B', 1, 100)
        game.use_powerup('A', 'ODDS_MANIPULATION', market=0)
        game.use_powerup('A', 'ODDS_MANIPULATION', market=1)
        self.finish(game)
        self.assertEqual([p.balance for p in game.players], [1111, 900, 1110])

    def test_card_lifecycle_registration_and_submitted_target(self):
        game = self.game({'D': 'DOUBLE_DOWN'})
        self.assertTrue(game.use_powerup('A', 'D'))
        self.assertFalse(game.reopen_registration())
        self.assertFalse(game.use_powerup('B', 'D'))
        game.set_bet('B', 0, 100)
        game.submit_bets('B')
        self.assertFalse(game.use_powerup('B', 'BETTING_LEAK'))
        fresh = Game(cards={'D': 'DOUBLE_DOWN'})
        self.assertIsNone(fresh.add_player('D'))
        self.assertEqual(fresh.used_cards, set())

    def test_registration_resumes_rejects_duplicates_and_persists(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, 'cards.json')
            reader = type('Reader', (), {})()
            scans = iter(['00010203', '00010203', '00010204'])
            reader.wait_for_card = lambda: next(scans)
            buzzer = Mock()
            with self.assertRaises(StopIteration):
                register_cards(reader, path, output=lambda text: None, buzzer=buzzer)
            self.assertEqual(buzzer.card_tap.call_count, 3)  # Includes the duplicate.
            self.assertEqual(load_cards(path), {'00010203': 'DOUBLE_DOWN', '00010204': 'DOUBLE_DOWN'})
            scans = iter(['CARD{}'.format(i) for i in range(13)])
            cards = register_cards(reader, path, output=lambda text: None)
            self.assertEqual(len(cards), 15)
            for kind, name, count in CARD_DECK:
                self.assertEqual(list(cards.values()).count(kind), count)
            self.assertEqual(load_cards(path), cards)

    def test_registration_adds_only_extra_raise_the_stakes(self):
        from card_registry import save_cards
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, 'cards.json')
            cards = {'{}{}'.format(kind, i): kind
                     for kind, name, count in CARD_DECK
                     for i in range(count - (1 if kind == 'RAISE_THE_STAKES' else 0))}
            save_cards(cards, path)
            reader = Mock()
            reader.wait_for_card.return_value = 'EXTRA'
            registered = register_cards(reader, path, output=lambda text: None)
            reader.wait_for_card.assert_called_once_with()
            self.assertEqual(registered, dict(cards, EXTRA='RAISE_THE_STAKES'))

    def test_registration_closes_buzzer_when_interrupted(self):
        import card_registry
        with patch('config.USE_BUZZER', True), patch('buzzer.Buzzer') as buzzer, \
                patch('rfid.RC522'), \
                patch('card_registry.register_cards', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                card_registry.main()
            buzzer.return_value.close.assert_called_once_with()

    def test_corrupt_registry_is_not_silently_discarded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, 'cards.json')
            with open(path, 'w') as output:
                output.write('{broken')
            with self.assertRaises(ValueError):
                load_cards(path)

    def test_buyout_scan_owner_then_confirm(self):
        game = self.game({'X': 'BUYOUT'})
        ui = UI([('card', 'A'), 'n', ('card', 'B'), 'n', 'n'])
        interface.play_powerup(ui, game, game.players[0], card='X', reader=object())
        self.assertEqual(game.buyouts, [(game.players[0], game.players[1])])
        self.assertIsNone(next(ui.keys, None))

    def test_cancel_does_not_consume(self):
        game = self.game({'X': 'BUYOUT'})
        interface.play_powerup(UI(['b']), game, game.players[0], card='X', reader=object())
        self.assertEqual(game.used_cards, set())

    def test_scan_from_turn_and_betting_leak_prompt_before_submit(self):
        game = self.game({'L': 'BETTING_LEAK'})
        game.set_bet('A', 0, 100)
        ui = UI([('card', 'L'), 'n', 'n', 'n', 'n', 'n', 'n'])
        interface.take_turn(ui, game, game.players[0], identified=True, reader=object())
        self.assertTrue(game.players[0].submitted)
        self.assertTrue(any('Show everyone bets' in lines for lines in ui.screens))
        self.assertIsNone(next(ui.keys, None))

    def test_scan_before_turn_requests_affected_player(self):
        game = self.game({'D': 'DOUBLE_DOWN'})
        ui = UI([('card', 'D'), ('card', 'B'), 'n', 'n', ('card', 'B')])
        self.assertIs(interface.identify_player(ui, game, object()), game.players[1])
        self.assertTrue(game.players[1].double_down)

    def test_console_card_menu_and_private_information_screen(self):
        game = self.game()
        ui = UI(['2', '2', 'n', 'n', 'n'])
        interface.play_powerup(ui, game, game.players[0])
        self.assertTrue(any('Worst: Sharks' in lines for lines in ui.screens))

    def test_bonus_ui_only_asks_for_market(self):
        game = self.game({'O': 'ODDS_MANIPULATION'})
        ui = UI(['1', 'n', 'n'])
        interface.play_powerup(ui, game, game.players[0], card='O', reader=object())
        self.assertEqual(game.market_bonuses, [10, 0, 0, 0])
        self.assertTrue(any('Wins pay +10%' in screen for screen in ui.screens))
        self.assertIsNone(next(ui.keys, None))

    def test_serial_console_accepts_team_keys_with_reader(self):
        poll = type('Poll', (), {'register': lambda *args: None,
                                'poll': lambda *args: [1]})()
        with patch('select.poll', return_value=poll, create=True), \
                patch('select.POLLIN', 1, create=True), \
                patch('sys.stdin', io.StringIO('3')), patch('builtins.print'):
            self.assertEqual(interface.Console().read_event(object()), '3')

    def test_inside_information_all_winners_explains_tie(self):
        game = self.game(rolls=(1, 1, 1, 1))
        game._outcomes = [True] * 4
        ui = UI(['n', 'n'])
        interface.play_powerup(ui, game, game.players[0], card='INSIDE_INFORMATION')
        self.assertTrue(any('All teams win (tie)' in lines for lines in ui.screens))


if __name__ == '__main__':
    unittest.main()
