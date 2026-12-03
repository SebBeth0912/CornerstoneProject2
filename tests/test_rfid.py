import unittest
from unittest.mock import patch

import config
import interface
from game import Game
from rfid import RC522, crc_a


class UI:
    def __init__(self, keys):
        self.keys = iter(keys)
        self.screens = []

    def show(self, *lines):
        self.screens.append(lines)

    def read(self):
        return next(self.keys)

    def read_event(self, reader):
        key = self.read()
        return ('card', reader.wait_for_card()) if key == 'tap' else key


class Reader:
    def __init__(self, cards):
        self.cards = iter(cards)

    def wait_for_card(self):
        return next(self.cards)


class RFIDTests(unittest.TestCase):
    def test_registration_duplicate_and_balance(self):
        game = Game()
        interface.register_players(UI(['tap', 'tap', 'tap', 'n']), game, Reader(['A', 'A', 'B']))
        self.assertEqual([p.rfid for p in game.players], ['A', 'B'])
        self.assertEqual([p.balance for p in game.players], [config.STARTING_BALANCE] * 2)

    def test_turn_rejects_unknown_out_and_submitted_without_reset(self):
        game = Game()
        a, b, c = [game.add_player(uid) for uid in ('A', 'B', 'C')]
        a.alive = False
        b.submitted = True
        c.balance = 123
        chosen = interface.identify_player(UI(['tap', 'n'] * 3 + ['tap']), game,
                                           Reader(['X', 'A', 'B', 'C']))
        self.assertIs(chosen, c)
        self.assertEqual(c.balance, 123)

    def test_complete_game_card_order(self):
        # Register A then B, but let B take the first turn.
        ui = UI(['tap', 'tap', 'n', 'n', 'n', 'n',
                 'tap', '2', '3', 'n', 'n', 'n',
                 'tap', '1', '3', 'n', 'n', 'n', 'n', 'n', 'n'])
        with patch('game.roll_results', return_value=[True, False, False, False]):
            game = interface.run_game(ui, Reader(['A', 'B', 'B', 'A']))
        self.assertEqual(game.phase, 'GAME_OVER')
        self.assertEqual(game.get_winner().rfid, 'A')
        self.assertIsNone(next(ui.keys, None))

    def test_registration_requires_two_and_auto_starts_at_six(self):
        game = Game()
        ui = UI(['n', 'tap', 'n', 'tap', 'tap', 'tap', 'tap', 'tap'])
        interface.register_players(ui, game, Reader(['A', 'B', 'C', 'D', 'E', 'F']))
        self.assertEqual(len(game.players), 6)
        self.assertIsNone(game.add_player('G'))
        self.assertIsNone(next(ui.keys, None))
        self.assertTrue(any('Need another player' in screen for screen in ui.screens))

    def test_back_adds_player_preserving_registration_and_scenario(self):
        game = Game()
        a = game.add_player('A')
        game.add_player('B')
        game.start_round()
        event = game.event
        self.assertFalse(interface.round_intro(UI(['n', 'b', 'b']), game))
        self.assertEqual(game.phase, 'SETUP')
        interface.register_players(UI(['tap', 'tap', 'n']), game, Reader(['A', 'C']))
        self.assertEqual([p.rfid for p in game.players], ['A', 'B', 'C'])
        self.assertIs(game.players[0], a)
        game.start_round(game.event)
        self.assertEqual(game.round, 1)
        self.assertIs(game.event, event)

    def test_back_from_card_prompt_and_registration_lock(self):
        game = Game()
        a = game.add_player('A')
        game.add_player('B')
        game.start_round()
        game.begin_betting()
        self.assertIsNone(interface.identify_player(UI(['b']), game, Reader([])))
        self.assertTrue(game.can_reopen_registration())
        game.set_bet('A', 0, 100)
        self.assertFalse(game.reopen_registration())
        self.assertEqual(a.bets[0], 100)
        self.assertEqual(game.phase, 'BETTING')

    def test_six_player_results_back_navigation(self):
        game = Game()
        for uid in 'ABCDEF':
            game.add_player(uid)
        game.phase = 'RESULTS'
        game.winners = [True, False, False, False]
        ui = UI(['n', 'n', 'b', 'n', 'n'])
        interface.show_results(ui, game)
        self.assertTrue(any(any(line.startswith('P6:') for line in screen)
                            for screen in ui.screens))
        self.assertTrue(all(len(screen) <= 4 for screen in ui.screens))
        self.assertEqual(ui.screens[1], ui.screens[3])

    def test_poll_card_held_card_and_rearm(self):
        reader = RC522.__new__(RC522)
        reader._last_poll = None
        reader._held = False
        reader._misses = 0
        now = [0]
        reader.ticks = lambda: now[0]
        reader.diff = lambda a, b: a - b
        scans = iter(['A', 'A', None, 'A', None, None, None, 'B'])
        reader.read_uid = lambda: next(scans)
        events = []
        for _ in range(8):
            events.append(reader.poll_card())
            self.assertIsNone(reader.poll_card())  # Rate-limited, no extra scan.
            now[0] += 100
        self.assertEqual(events, ['A', None, None, None, None, None, None, 'B'])

    def test_crc_known_halt_frame(self):
        self.assertEqual(crc_a(b'\x50\x00'), b'\x57\xcd')

    def test_full_game_reopens_registration_from_turn_prompt(self):
        ui = UI(['tap', 'tap', 'n', 'n', 'n', 'n', 'b',
                 'tap', 'n', 'n', 'n', 'n',
                 'tap', '1', '3', 'n', 'n', 'n',
                 'tap', '2', '3', 'n', 'n', 'n',
                 'tap', '2', '3', 'n', 'n', 'n', 'n', 'n', 'n'])
        with patch('game.roll_results', return_value=[True, False, False, False]):
            game = interface.run_game(ui, Reader(['A', 'B', 'C', 'A', 'B', 'C']))
        self.assertEqual(len(game.players), 3)
        self.assertEqual(game.round, 1)
        self.assertEqual(game.get_winner().rfid, 'A')
        self.assertIsNone(next(ui.keys, None))

    def test_full_six_player_game(self):
        keys = ['tap'] * 6 + ['n', 'n', 'n']
        for team in ['1', '2', '2', '2', '2', '2']:
            keys += ['tap', team, '3', 'n', 'n', 'n']
        ui = UI(keys + ['n'] * 4)
        with patch('game.roll_results', return_value=[True, False, False, False]):
            game = interface.run_game(ui, Reader(list('ABCDEFABCDEF')))
        self.assertEqual(game.get_winner().rfid, 'A')
        self.assertEqual(len(game.players), 6)
        self.assertTrue(all(len(screen) <= 4 for screen in ui.screens))
        self.assertIsNone(next(ui.keys, None))

    def read_script(self, blocks, corrupt_bcc=False, corrupt_sak=False):
        reader = RC522.__new__(RC522)
        replies = [(b'\x04\x00', 16)]
        for i, block in enumerate(blocks):
            bcc = block[0] ^ block[1] ^ block[2] ^ block[3]
            replies.append((block + bytes((bcc ^ int(corrupt_bcc),)), 40))
            sak = bytes((4 if i < len(blocks) - 1 else 0,))
            replies.append((sak + (b'\x00\x00' if corrupt_sak else crc_a(sak)), 24))
        replies.append(None)  # Halt gets no response.
        stream = iter(replies)
        reader.exchange = lambda *args: next(stream)
        return reader.read_uid()

    def test_uid_lengths_preserve_leading_zero(self):
        self.assertEqual(self.read_script([bytes((0, 1, 2, 3))]), '00010203')
        self.assertEqual(self.read_script([bytes((0x88, 0, 1, 2)), bytes((3, 4, 5, 6))]),
                         '00010203040506')
        self.assertEqual(self.read_script([bytes((0x88, 0, 1, 2)), bytes((0x88, 3, 4, 5)),
                                           bytes((6, 7, 8, 9))]), '00010203040506070809')

    def test_corrupt_card_response_rejected(self):
        self.assertIsNone(self.read_script([bytes((0, 1, 2, 3))], corrupt_bcc=True))
        self.assertIsNone(self.read_script([bytes((0, 1, 2, 3))], corrupt_sak=True))

    def test_card_must_be_removed_stably(self):
        reader = RC522.__new__(RC522)
        scans = iter([None, 'A', 'A', None, 'A', None, None, None])
        reader.read_uid = lambda: next(scans)
        reader.sleep = lambda ms: None
        self.assertEqual(reader.wait_for_card(), 'A')
        self.assertIsNone(next(scans, None))


if __name__ == '__main__':
    unittest.main()
