import unittest


class Checks(unittest.TestCase):
    def test_game_rules(self):
        # Optional checks. Run this file separately from main.py.
        import config
        from game import Game
        from events import EVENTS, EventDeck
        
        game = Game()
        first = game.add_player("A")
        second = game.add_player("B")
        assert game.add_player("A") is None
        assert not game.set_bet("A", 0, 100)
        
        event = {"hint": ["Test", "", "", ""], "chances": [100, 0, 100, 0]}
        assert game.start_round(event)
        assert game.match_results() is None
        assert game.begin_betting()
        minimum = config.STARTING_MINIMUM
        assert not game.submit_bets("A")
        assert game.set_bet("A", 0, minimum - 1)
        assert not game.submit_bets("A")
        assert game.amount_to_minimum("A") == 1
        assert game.set_bet("A", 2, 1)
        assert not game.set_bet("A", 1, first.balance)
        assert game.submit_bets("A")
        assert not game.set_bet("A", 0, 0)
        assert not game.resolve_round()
        assert game.set_bet("B", 1, minimum)
        assert game.submit_bets("B")
        assert game.resolve_round()
        assert first.balance == config.STARTING_BALANCE + minimum
        assert second.balance == config.STARTING_BALANCE - minimum
        assert game.match_results() == [True, False, True, False]
        assert not game.resolve_round()
        
        first.used_powerup = True
        assert game.start_round(event)
        assert game.round_minimum() == minimum + config.MINIMUM_INCREASE
        assert first.bets == [0, 0, 0, 0]
        assert not first.submitted
        assert not first.used_powerup
        
        # A player below the minimum must bet everything.
        second.balance = 50
        assert game.minimum_bet("B") == 50
        assert game.begin_betting()
        assert game.set_bet("B", 1, 49)
        assert not game.submit_bets("B")
        assert game.set_bet("B", 1, 50)
        assert game.submit_bets("B")
        assert game.set_bet("A", 0, game.minimum_bet("A"))
        assert game.submit_bets("A")
        assert game.resolve_round()
        assert second.balance == 0
        assert not second.alive
        assert game.get_winner() == first
        assert not game.start_round()
        
        # Everyone can lose on the same round.
        game = Game()
        game.add_player("A")
        game.add_player("B")
        game.start_round(event)
        game.begin_betting()
        for player in game.players:
            game.set_bet(player.rfid, 1, player.balance)
            game.submit_bets(player.rfid)
        game.resolve_round()
        assert game.phase == "GAME_OVER"
        assert game.get_winner() is None
        
        # Every event fits the LCD and has four match results.
        for event in EVENTS:
            assert len(event["hint"]) == 4
            assert len(event["chances"]) == 4
            for chance in event["chances"]:
                assert 0 <= chance <= 100
            for line in event["hint"]:
                assert len(line) <= 20
        
        deck = EventDeck()
        for cycle in range(3):
            seen = []
            for number in range(len(EVENTS)):
                event = deck.next_event()
                assert event not in seen
                seen.append(event)
        
        print("All sports game checks passed.")
