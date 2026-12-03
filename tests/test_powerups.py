import unittest


class Checks(unittest.TestCase):
    def test_powerups(self):
        # Optional tests for power-ups and chance-based results.
        from game import Game
        import events
        
        game = Game()
        player = game.add_player("A")
        game.add_player("B")
        event = {"hint": ["Test", "", "", ""], "chances": [100, 0, 100, 0]}
        assert not game.use_powerup("A", "ALL_IN")
        game.start_round(event)
        game.begin_betting()
        
        assert not game.use_powerup("missing", "ALL_IN")
        assert not game.use_powerup("A", "UNKNOWN")
        assert not player.used_powerup
        assert game.use_powerup("A", "DOUBLE_MINIMUM")
        assert game.minimum_bet("A") == 200
        assert game.use_powerup("A", "DOUBLE_MINIMUM")
        assert game.minimum_bet("A") == 200
        game.set_bet("A", 0, 100)
        assert not game.submit_bets("A")
        assert game.amount_to_minimum("A") == 100
        
        assert game.use_powerup("A", "ALL_IN")
        assert game.minimum_bet("A") == player.balance
        assert not game.submit_bets("A")
        assert game.use_powerup("A", "ONE_TEAM")
        assert player.bets == [100, 0, 0, 0]
        assert game.set_bet("A", 2, 900)
        assert not game.submit_bets("A")  # All-in is met, but bets are split.
        assert game.set_bet("A", 0, 0)
        assert game.set_bet("A", 2, 1000)
        # The player can still switch their choice before submitting.
        assert game.set_bet("A", 2, 0)
        assert game.set_bet("A", 3, 100)
        assert not player.used_powerup
        
        # An attack does not prevent the current player from using a self card.
        assert game.use_powerup("A", "CLEAR_EFFECTS")
        assert player.used_powerup
        assert game.minimum_bet("A") == 100
        assert not player.one_team_only
        assert game.set_bet("A", 0, 100)
        assert not game.use_powerup("A", "CLEAR_EFFECTS")
        
        # A later attack still applies. No attacker identity is needed.
        assert game.use_powerup("A", "ALL_IN")
        assert game.use_powerup("A", "ONE_TEAM")
        assert game.set_bet("A", 0, 0)
        assert game.set_bet("A", 3, 0)
        assert game.set_bet("A", 1, player.balance)
        assert game.submit_bets("A")
        assert not game.use_powerup("A", "CLEAR_EFFECTS")
        assert not game.use_powerup("A", "DOUBLE_MINIMUM")
        game.set_bet("B", 0, 100)
        game.submit_bets("B")
        assert game.resolve_round()
        assert player.balance == 0
        
        # Reset removes all restrictions and the self-card usage flag.
        player.reset_round()
        assert not player.used_powerup
        assert not player.forced_all_in
        assert player.minimum_multiplier == 1
        assert not player.one_team_only
        
        # Doubling cannot require more than the player's balance.
        game = Game()
        player = game.add_player("A")
        game.add_player("B")
        player.balance = 150
        game.start_round(event)
        game.use_powerup("A", "DOUBLE_MINIMUM")
        assert game.minimum_bet("A") == 150
        
        # Check the 75% boundary exactly, without a flaky statistical test.
        original_randint = events.random.randint
        def roll_75(low, high):
            return 75
        events.random.randint = roll_75
        assert events.roll_results({"chances": [0, 74, 75, 100]}) == [False, False, True, True]
        def roll_76(low, high):
            return 76
        events.random.randint = roll_76
        assert events.roll_results({"chances": [0, 75, 76, 100]}) == [False, False, True, True]
        events.random.randint = original_randint
        
        print("All power-up and probability checks passed.")
