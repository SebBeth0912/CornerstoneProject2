import unittest
from unittest.mock import Mock, patch

from buzzer import Buzzer
from game import Game
import interface


class BuzzerTests(unittest.TestCase):
    def make_buzzer(self):
        buzzer = Buzzer.__new__(Buzzer)
        buzzer.pwm = Mock()
        buzzer.sleep = Mock()
        return buzzer

    def test_tap_is_short_and_ends_silent(self):
        buzzer = self.make_buzzer()
        buzzer.card_tap()
        buzzer.sleep.assert_called_once_with(60)
        buzzer.pwm.freq.assert_called_once_with(1800)
        self.assertEqual(buzzer.pwm.duty_u16.call_args_list[-1].args, (0,))

    def test_interrupted_melody_ends_silent(self):
        buzzer = self.make_buzzer()
        buzzer.sleep.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            buzzer.market_reveal()
        self.assertEqual(buzzer.pwm.duty_u16.call_args_list[-1].args, (0,))
        buzzer.close()
        buzzer.pwm.deinit.assert_called_once()

    def test_melody_has_three_short_notes_and_long_finish(self):
        buzzer = self.make_buzzer()
        buzzer.market_reveal()
        durations = [call.args[0] for call in buzzer.sleep.call_args_list]
        self.assertEqual(durations[::2], [90, 90, 90, 280])
        self.assertEqual(buzzer.pwm.freq.call_count, 4)
        self.assertEqual(buzzer.pwm.duty_u16.call_args_list[-1].args, (0,))

    def test_registration_beeps_for_each_tap_including_duplicates(self):
        ui = Mock()
        ui.read_event.side_effect = [('card', 'A'), ('card', 'A'),
                                     ('card', 'B'), 'n']
        game = Game()
        interface.register_players(ui, game, reader=object())
        self.assertEqual(ui.buzzer.card_tap.call_count, 3)
        self.assertEqual(len(game.players), 2)

    def test_identification_beeps_for_unknown_and_valid_cards(self):
        ui = Mock()
        ui.read_event.side_effect = [('card', 'unknown'), ('card', 'A')]
        ui.read.return_value = 'n'
        game = Game()
        player = game.add_player('A')
        self.assertIs(interface.identify_player(ui, game, object()), player)
        self.assertEqual(ui.buzzer.card_tap.call_count, 2)

    def test_reveal_plays_after_display_and_does_not_repeat_on_back(self):
        ui = Mock()
        ui.read.side_effect = ['n', 'b', 'n', 'n']
        game = Game()
        game.add_player('A')
        game.add_player('B')
        game.phase = 'RESULTS'
        game.winners = [True, False, True, False]
        interface.show_results(ui, game)
        ui.buzzer.market_reveal.assert_called_once()
        calls = ui.mock_calls
        self.assertEqual(calls[0][0], 'show')
        self.assertEqual(calls[1][0], 'buzzer.market_reveal')

    def test_conflicting_gpio_rejected_before_pwm_initialization(self):
        import config
        machine = Mock()
        with patch.dict('sys.modules', {'machine': machine}), \
                patch('time.sleep_ms', create=True), \
                patch.object(config, 'USE_PANEL', True), \
                patch.object(config, 'BUZZER_GPIO', config.NEXT_GPIO):
            with self.assertRaises(ValueError):
                Buzzer()
        machine.PWM.assert_not_called()
