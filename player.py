import config


class Player:
    """Store one player's identity, balance, bets, and current-round effects"""

    ## Initialization

    def __init__(self, player_id, rfid):
        """Create a player with the configured starting balance

        player_id is the displayed player number; rfid is the card UID
        Start with four bets of 0 and no effects
        """
        # Register player number and card id
        self.id = player_id
        self.rfid = rfid

        # Set starting balance and initial round state
        self.balance = config.STARTING_BALANCE
        self.bets = [0, 0, 0, 0] # All bets start at 0. Used to store the amount bet on each team per player
        self.alive = True # The player starts alive (duh), boolean used to track if player has gone bankrupt or not
        self.submitted = False # Tracks if player has submitter their bets for the current round. Prevents further changes to bets after submission

        # Effects tracking for the current round. Reset at the end of each round
        self.minimum_multiplier = 1 # Multiplier for the minimum bet. Affected by the Raise The Stakes powerup. Default is 1, can be set to 2 if the powerup is used
        self.double_down = False # Tracks if the player has used the Double Down powerup
        self.loss_insurance = False # Tracks if the player has used Loss Insurance
        self.betting_leak = False # Tracks if someone has used Betting Leak powerup on player
        self.inside_information = None # Tracks if the player has used Inside Information


    ## Function Definitions

    def set_bet(self, team, amount):
        """Replace one team's wager and return whether the change succeeded

        team is an integer index from 0 to 3 in config.TEAM_NAMES order;
        amount is the new total wager on that team, not an increment
        Rejects negative amounts, invalid indexes, totals above the balance,
        and changes by eliminated or submitted players
        Submission checks the minimum wager separately
        """
        # Make sure player trying to set bet is still in the game and has not already submitted their bets for the round
        if (not self.alive) or self.submitted:
            return False

        # Ensure valid team number and positive bet amount (shouldn't come up in pico gameplay but was used for testing)
        if team < 0 or team > 3 or amount < 0:
            return False

        # Check if new total after this change would exceed the player's balance. If so, reject the change
        total = sum(self.bets) - self.bets[team] + amount
        if total > self.balance:
            return False

        # If all checks pass, set the new bet amount for the specified team and return True to indicate success
        self.bets[team] = amount
        return True


    def required_bet(self, round_minimum):
        """Return the minimum total bet after applied power ups

        Multiply the round minimum by minimum_multiplier, capped at the
        player's balance
        """

        minimum = round_minimum * self.minimum_multiplier # Find minimum bet, which is doubled with power up effect Raise The Stakes

        return min(minimum, self.balance) # If minimum is more than player's total balance, minumum becomes their total


    def submit_bets(self, round_minimum):
        """Check that bets are valid and mark the player as having submitted them

        Reject eliminated or already submitted players and totals below the
        adjusted minimum
        Successful submission sets submitted without deducting money
        """

        # Check if player is still in the game and has not already submitted their bets for the round
        if not self.alive or self.submitted:
            return False

        # Check if the total of the player's bets meets required minimum bet for the round. If not, reject the submission
        minimum = self.required_bet(round_minimum)
        if sum(self.bets) < minimum:
            return False

        # If checks pass, mark the player as having submitted their bets and return True to indicate success
        self.submitted = True
        return True


    def round_profit(self, winners, market_bonuses=None):
        """Calculate round winnings for player based on team wins and losses

        Args:
            winners: Four win/loss booleans in team order
            market_bonuses: Four extra profit percentages, or None for zeros. Applies for Market Bonus powerup

        Winning bets earn their amount plus bonus if applicable; losing bets
        lose their amount.
        Double Down halves a loss, rounding its magnitude down.
        Buyout transfers and the zero balance floor are handled separately by Game.py
        """

        # Conditional statement to determine market bonuses. Checks if bonuses exits, if so it saves their values, if not it sets them to 0 for all teams
        bonuses = market_bonuses if market_bonuses is not None else [0, 0, 0, 0]

        # Calculate profit based on bets, wins/losses, and bonuses
        profit = 0
        for amount, won, bonus in zip(self.bets, winners, bonuses): # zip creates a tuple for each index across the three lists, allowing us to iterate through them simultaneously
            if won:
                profit += amount + (amount * bonus // 100) # Calculate winning profit: Bet amount + bonus percentage. Integer division is used to keep round numbers
            else:
                profit -= amount # If loss, subtract the bet amount from profit

        # Apply Double Down effect if applicable
        if self.double_down:
            profit *= 2

        # Apply Loss Insurance effect if applicable
        if profit < 0 and self.loss_insurance:
            profit = -((-profit) // 2) # Negative signs used so that integer division rounds down for negative numbers

        return profit


    def reset_round(self):
        """Clear bets, submission status, and every round-specific effect

        Keeps the player's identity, balance, and alive status unchanged
        """

        # Reset bet amounts and submission status
        self.bets = [0, 0, 0, 0]
        self.submitted = False

        # Reset round specific effects
        self.minimum_multiplier = 1
        self.double_down = False
        self.loss_insurance = False
        self.betting_leak = False
        self.inside_information = None
