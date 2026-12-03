import unittest

from encoder import Decoder
from game import Game
from interface import Panel, edit_bet


class EncoderTests(unittest.TestCase):
    def feed(self, decoder, states):
        for state in states:
            decoder.update(state)

    def test_turns_and_bounce(self):
        decoder = Decoder()
        self.feed(decoder, [1, 3, 1, 0, 1, 0, 2, 3])
        self.assertEqual(decoder.pending, 1)
        self.feed(decoder, [2, 0, 1, 3])
        self.assertEqual(decoder.pending, 0)

    def test_partial_reversal_and_invalid_edges(self):
        decoder = Decoder()
        self.feed(decoder, [1, 0, 1, 3])
        self.assertEqual(decoder.pending, 0)
        self.feed(decoder, [0, 3, 0, 3])
        self.assertEqual(decoder.pending, 0)
        self.feed(decoder, [1, 0, 2, 3])
        self.assertEqual(decoder.pending, 1)

    def test_reverse_and_half_step_configuration(self):
        decoder = Decoder(reverse=True)
        self.feed(decoder, [1, 0, 2, 3])
        self.assertEqual(decoder.pending, -1)
        decoder = Decoder(edges=2)
        self.feed(decoder, [1, 0, 2, 3])
        self.assertEqual(decoder.pending, 2)

    def test_pending_saturation_can_reverse(self):
        decoder = Decoder()
        decoder.pending = 1000
        self.feed(decoder, [1, 0, 2, 3, 2, 0, 1, 3])
        self.assertEqual(decoder.pending, 999)

    def edit(self, keys, initial=0):
        class UI:
            has_encoder = True

            def __init__(self):
                self.keys = iter(keys)
                self.screens = []

            def show(self, *lines):
                self.screens.append(lines)
                assert len(lines) == 4
                assert all(len(line) <= 20 for line in lines)

            def read(self):
                return next(self.keys)

        game = Game()
        player = game.add_player('A')
        game.add_player('B')
        game.start_round()
        game.begin_betting()
        player.balance = 105
        game.set_bet('A', 1, 40)
        game.set_bet('A', 0, initial)
        ui = UI()
        edit_bet(ui, game, player, 0)
        return player, ui

    def test_rotation_respects_other_bets_and_non_step_maximum(self):
        player, ui = self.edit([100, 'n'])
        self.assertEqual(player.bets, [65, 40, 0, 0])
        self.assertIn('Bet $65 / $65', ui.screens[-1])

    def test_rotation_decrease_and_zero_limit(self):
        player, _ = self.edit([3, -1, 'n'])
        self.assertEqual(player.bets[0], 20)
        player, _ = self.edit([-100, 'n'], initial=30)
        self.assertEqual(player.bets[0], 0)

    def test_cancel_leaves_original_bet(self):
        player, _ = self.edit([3, 'b'], initial=10)
        self.assertEqual(player.bets[0], 10)

    def test_lcd_only_redraws_changed_rows_and_erases_old_text(self):
        panel = Panel.__new__(Panel)
        panel.rows = [None] * 4
        writes = []
        panel.write = lambda *args: writes.append(args)
        panel.show('Tigers', 'Bet $100')
        self.assertEqual(len(writes), 84)
        writes.clear()
        panel.show('Tigers', 'Bet $100')
        self.assertEqual(writes, [])
        panel.show('Tigers', 'Bet $0')
        self.assertEqual(len(writes), 21)
        self.assertEqual(panel.rows[1], 'Bet $0' + ' ' * 14)


if __name__ == '__main__':
    unittest.main()
