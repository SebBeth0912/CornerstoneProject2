import unittest


class Checks(unittest.TestCase):
    def test_interface_flow(self):
        """Scripted input tests for the playable Pico interface (no hardware needed)."""
        from unittest.mock import patch
        import interface as app
        from game import Game
        
        
        class ScriptedUI:
            def __init__(self, keys):
                self.keys = iter(keys)
                self.screens = []
        
            def show(self, *lines):
                assert len(lines) <= 4
                self.screens.append(lines)
        
            def read(self):
                return next(self.keys)

            def read_event(self, reader):
                return self.read()
        
            def done(self):
                assert next(self.keys, None) is None
        
        
        # Full two-player game: all-in winner, eliminated opponent, results and end.
        for outcomes, expected_winner in (([True, False, False, False], 1),
                                          ([False, False, False, False], None)):
            ui = ScriptedUI(['1', '1', 'n', 'n', 'n', 'n',
                             'n', '1', '3', 'n', 'n', 'n',
                             'n', '2', '3', 'n', 'n', 'n', 'n', 'n', 'n'])
            with patch('game.roll_results', return_value=outcomes):
                game = app.run_game(ui)
            assert game.phase == 'GAME_OVER'
            winner = game.get_winner()
            assert (winner.id if winner else None) == expected_winner
            ui.done()
        
        # Minimum enforcement, cancel editing, split bets, ONE_TEAM rejection,
        # clear bets, and finally a legal all-in submission.
        game = Game()
        p = game.add_player('A')
        game.add_player('B')
        game.start_round()
        game.begin_betting()
        ui = ScriptedUI(['n', 'n', 'n',  # intro, rejected submit, dismiss
                         '1', '3', 'b',  # cancel all-in edit
                         '1', '1', 'n',  # $10 on team 1
                         '2', '3', 'n',  # rest on team 2
                         'b', '2', '3', 'n', 'n',  # ONE_TEAM, dismiss, return
                         'n', 'n',  # rejected split, dismiss
                         'b', '3', 'n',  # clear all, return
                         '1', '3', 'n', 'n', 'n'])
        app.take_turn(ui, game, p)
        assert p.submitted and p.bets == [p.balance, 0, 0, 0]
        assert any('Bet below minimum' in screen for screen in ui.screens)
        assert any('ONE_TEAM active' in screen for screen in ui.screens)
        ui.done()
        print('All playable Pico checks passed.')
        
