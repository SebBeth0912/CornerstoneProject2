import config


class Player:
    """Store one player's identity, balance, bets, and current-round effects"""

    def __init__(self, player_id, rfid):
        """Create a living player with the configured starting balance

        player_id is the displayed player number; rfid is the physical or
        simulated card identifier. Start with four zero bets and no effects
        """
        self.id = player_id
        self.rfid = rfid

        self.balance = config.STARTING_BALANCE
        self.bets = [0, 0, 0, 0]
        self.alive = True
        self.submitted = False

        self.used_powerup = False
        self.forced_all_in = False
        self.minimum_multiplier = 1
        self.one_team_only = False
        self.double_down = False
        self.loss_insurance = False
        self.betting_leak = False
        self.inside_information = None

    def set_bet(self, team, amount):
        """Replace one team's wager and return whether the change succeeded

        team is an integer index from 0 to 3 in config.TEAM_NAMES order;
        amount is the new total wager on that team, not an increment
        Reject negative amounts, invalid indexes, totals above the balance,
        and changes by eliminated or submitted players. Submission checks
        the minimum wager and one-team restriction separately
        """
        if not self.alive or self.submitted:
            return False

        if team < 0 or team > 3 or amount < 0:
            return False

        # Replace this team's old bet when checking the total
        total = sum(self.bets) - self.bets[team] + amount
        if total > self.balance:
            return False

        self.bets[team] = amount
        return True

    def required_bet(self, round_minimum):
        """Return the minimum total wager after this player's restrictions

        Forced all-in requires the entire balance. Otherwise multiply the
        round minimum by minimum_multiplier, capped at the player's balance
        """
        if self.forced_all_in:
            return self.balance

        minimum = round_minimum * self.minimum_multiplier
        return min(minimum, self.balance)

    def submit_bets(self, round_minimum):
        """Lock this player's bets if eligible and return True on success

        Reject eliminated or already submitted players, totals below the
        adjusted minimum, and multiple positive bets when one_team_only is
        active. Successful submission sets submitted without deducting money
        """
        if not self.alive or self.submitted:
            return False

        minimum = self.required_bet(round_minimum)
        if sum(self.bets) < minimum:
            return False

        if self.one_team_only:
            teams_bet_on = 0
            for amount in self.bets:
                if amount > 0:
                    teams_bet_on += 1

            if teams_bet_on > 1:
                return False

        self.submitted = True
        return True

    def round_profit(self, winners, market_bonuses=None):
        """Calculate signed net winnings without changing the player's state

        Args:
            winners: Four win/loss booleans in team order
            market_bonuses: Four extra profit percentages, or None for zeros

        Winning bets earn their amount plus a whole-dollar bonus; losing bets
        lose their amount. Apply Double Down to the net result, then halve
        an insured net loss, rounding its magnitude down. Buyout transfers
        and the zero-balance floor are handled separately by Game
        """
        bonuses = market_bonuses if market_bonuses is not None else [0, 0, 0, 0]
        profit = sum(
            amount + amount * bonus // 100 if won else -amount
            for amount, won, bonus in zip(self.bets, winners, bonuses)
        )

        if self.double_down:
            profit *= 2

        if profit < 0 and self.loss_insurance:
            # Whole-dollar game: round the reduced loss down.
            profit = -((-profit) // 2)

        return profit

    def apply_results(self, winners):
        """Settle team-order win/loss booleans directly into this balance

        Apply round_profit without market bonuses or Buyout transfers. Clamp
        a nonpositive balance to zero and mark the player eliminated. Normal
        game settlement uses Game.resolve_round to include shared effects
        """
        self.balance += self.round_profit(winners)
        if self.balance <= 0:
            self.balance = 0
            self.alive = False

    def reset_round(self):
        """Clear bets, submission status, and every round-specific effect

        Keep the player's identity, balance, and alive status unchanged
        """
        self.bets = [0, 0, 0, 0]
        self.submitted = False

        self.used_powerup = False
        self.forced_all_in = False
        self.minimum_multiplier = 1
        self.one_team_only = False
        self.double_down = False
        self.loss_insurance = False
        self.betting_leak = False
        self.inside_information = None
