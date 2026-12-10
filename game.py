# Pulls classes and functions from other files to be used in this file
from player import Player
import config
from events import EventDeck, roll_results
from powerups import apply_powerup
from card_registry import load_cards


class Game:
    """Coordinate players, round phases, physical powerups, and settlement"""

    def __init__(self):
        """Create an empty game in setup mode ready for player registration"""

        # Empty list to start, will be filled with Player objects as they register
        self.players = []

        # Game starts at round 0 in setup phase with no current event, no winners, and a full event deck
        # Events represent a group of hints and their corresponding win/loss chances for each team
        self.round = 0
        self.phase = "SETUP"
        self.event = None
        self.event_deck = EventDeck() # This "deck" is a list of events that will be drawn from randomly, without repeats, until the deck is empty
        self.winners = None

        self.cards = load_cards() # Load the card registry from the JSON file on Pico, which maps physical card UIDs to their corresponding powerup types
        self.buyouts = [] # Keeps track of all Buyout powerups played in the current round, as a list of tuples (target_player, owner_player)
        self.market_bonuses = [0, 0, 0, 0] # Tracks bonuses from Odds Manipulation powerup
        self._outcomes = None # Stores the hidden win/loss results for the current round
        self.first_turn_started = False # Used to determine if user can reopen player registration still

    def add_player(self, rfid):
        """Register a unique player card during setup and return its Player object

        Assign the next player number and starting balance. Return None if
        setup has ended, six players already joined, the UID is registered
        as a powerup, or the player card has already joined
        """
        
        # 3 checks in one; if the game is not in setup phase, if there are already 6 players, or if the card is a powerup card, return None
        if self.phase != "SETUP" or len(self.players) >= 6 or rfid in self.cards: 
            return None

        # Prevent duplicate RFID registrations
        if self.get_player(rfid) is not None:
            return None

        player_id = len(self.players) + 1 # Assign the next player number based on the current number of players
        player = Player(player_id, rfid) # Create a new Player object with the assigned player number and the provided RFID

        # Add the new Player object to the list of players in the game and return Player object
        self.players.append(player) 
        return player


    def can_reopen_registration(self):
        """Checks if first player's turn has started
        
        Return True if the game is still in round 1 and the first turn has not started yet"""

        # Check that game is still in first round, in either HINT or BETTING phase, and that the first turn has not started yet
        return (self.round == 1 and self.phase in ('HINT', 'BETTING')
                and not self.first_turn_started)


    def reopen_registration(self):
        """Return to SETUP and round zero if allowed; report success as a boolean"""

        # Check that registration can be reopened, if not return False
        if not self.can_reopen_registration():
            return False

        # Reset the game state to allow new player registration
        self.phase = 'SETUP'
        self.round = 0
        return True


    def get_player(self, rfid):
        """Return the Player matching a card UID, or None"""

        # Check all registered players for a matching RFID, return the Player object if found,
        for player in self.players:
            if player.rfid == rfid:
                return player

        # If no matching player is found, return None
        return None


    def active_players(self):
        """Return a new list of still living Player objects in registration order"""
        active = []

        # Goes through all players and makes list of players that are still alive
        for player in self.players:
            if player.alive:
                active.append(player)

        return active


    def start_round(self, event=None):
        """Initialize the next round, enter HINT phase, and return True on success

        Args:
            event: Optional parameter to specify the event to use for the round; if None, draw one from the event deck

        Requires SETUP or RESULTS phase to be active and at least two living players. Clears their
        round state, Buyouts, and market bonuses, increment the round, and
        draw hidden outcomes once. Returns False when the phase or number of living players prevents starting
        """

        # Check that hint phase is the correct next phase
        if self.phase not in ("SETUP", "RESULTS"):
            return False

        # Check that there are at least 2 active players to start the round
        if len(self.active_players()) < 2:
            return False

        # Draw next event if not provided
        if event is None:
            event = self.event_deck.next_event()
        self.event = event
        
        # Reset round winners and increment round number
        self.winners = None
        self.round += 1

        # Reset Powerup states for round
        self.buyouts = []
        self.market_bonuses = [0, 0, 0, 0]

        # Draw next event outcomes and store them for round resolution
        self._outcomes = roll_results(self.event)


        # Reset each active player's round state
        for player in self.active_players():
            player.reset_round()

        # Set the phase to HINT and return True to indicate successful round start
        self.phase = "HINT"
        return True


    def current_hint_lines(self):
        """Return the current scenario's hint lines, or None before selection"""
        
        # Make sure active event is already selected
        if self.event is None:
            return None

        # Return the hint lines for the current event
        return self.event["hint"]


    def match_results(self):
        """Return team order win/loss booleans after resolution, else None

        Only exposes winner list if phase is RESULTS or GAME_OVER
        """
        # Keep match results hidden until betting is finished
        if self.phase not in ("RESULTS", "GAME_OVER"):
            return None

        # Return the winners list, which contains booleans indicating which teams won or lost in the current round
        return self.winners


    def begin_betting(self):
        """Move from HINT to BETTING; return False if in any other phase"""
        
        # Check that game is in hint phase
        if self.phase != "HINT":
            return False

        # Change phase to betting and return True to indicate successful transition
        self.phase = "BETTING"
        return True


    def set_bet(self, rfid, team, amount):
        """Replace a player's team wager during BETTING; return success as boolean

        rfid identifies the player, team is an integer index from 0 to 3,
        and amount is the replacement wager, not an increment. Return False
        for the wrong phase, an unknown player, or Player.set_bet rejection
        """
        
        # Check that game is in betting phase
        if self.phase != "BETTING":
            return False

        # Identify scanned player
        player = self.get_player(rfid)

        # Check that player exists, if not return False
        if player is None:
            return False

        # Call the Player.set_bet method to set the player's bet for the specified team and amount, returning the result (True for success, False for failure)
        return player.set_bet(team, amount)


    def round_minimum(self):
        """Return the round's base minimum total wager, or zero before round one

        Starts at config.STARTING_MINIMUM and adds config.MINIMUM_INCREASE
        for each subsequent round, before individual player restrictions
        """

        # return zero before round one
        if self.round == 0:
            return 0

        # Calculate the round's base minimum total wager based on the starting minimum and the increase per round
        return config.STARTING_MINIMUM + (self.round - 1) * config.MINIMUM_INCREASE


    def minimum_bet(self, rfid):
        """Return a player's required minimum wager after effects and balance cap

        Return None if the UID is unknown or the player is eliminated
        """

        # Get relevant player object from rfid and confirm they exist and are still alive
        player = self.get_player(rfid)
        if player is None or not player.alive:
            return None

        # Return the player's required minimum wager after applying any effects and capping by their balance (logic handled in player class)
        return player.required_bet(self.round_minimum())


    def use_powerup(self, rfid, card, recipient_rfid=None, market=None):
        """Apply a powerup during HINT/BETTING phase and report success as a boolean

        Args:
            rfid: UID of the player receiving the effect
            card: Registered physical powerup UID
            recipient_rfid: Another living player's UID (Used for Buyout powerup)
            market: Integer team index 0-3, required for Odds Manipulation

        The affected player must be alive and unsubmitted. Reject unknown
        UIDs, invalid choices, and nonstacking repeat effects.
        Inside Information stores all teams tied for the worst drawn result;
        Buyout queues transfers; Odds Manipulation adds 10 bonus percentage
        points for winning bets on the selected team across all players
        """
        # rfid belongs to the player receiving the effect, not the attacker
        if self.phase not in ("HINT", "BETTING"):
            return False

        player = self.get_player(rfid)
        if player is None or not player.alive or player.submitted:
            return False

        if card not in self.cards:
            return False

        card = self.cards[card]

        if card == 'BUYOUT':
            recipient = self.get_player(recipient_rfid)
            if recipient is None or not recipient.alive or recipient is player:
                return False

            # Two physical Buyouts can claim 25% each of the same original profit.
            if sum(1 for target, owner in self.buyouts if target is player) >= 4:
                return False

            self.buyouts.append((player, recipient))

        elif card == 'INSIDE_INFORMATION':
            if player.inside_information is not None:
                return False

            worst = [i for i, won in enumerate(self._outcomes) if not won]
            player.inside_information = worst or list(range(4))

        elif card == 'ODDS_MANIPULATION':
            if type(market) is not int or not 0 <= market < 4:
                return False

            self.market_bonuses[market] += 10

        elif not apply_powerup(player, card):
            return False

        return True

    def amount_to_minimum(self, rfid):
        """Return the additional wager needed to submit, never less than zero

        Return None for an unknown or eliminated player. Subtract all current
        bets from the player's adjusted minimum, capped by their balance
        """
        # Extra money the player needs to bet before submitting
        minimum = self.minimum_bet(rfid)
        if minimum is None:
            return None

        return max(0, minimum - sum(self.get_player(rfid).bets))

    def submit_bets(self, rfid):
        """Validate and lock a player's bets during BETTING; return success

        Return False for the wrong phase, an unknown UID, or any eligibility
        or wager restriction rejected by Player.submit_bets
        """
        if self.phase != "BETTING":
            return False

        player = self.get_player(rfid)

        if player is None:
            return False

        return player.submit_bets(self.round_minimum())

    def all_bets_submitted(self):
        """Return whether every living player submitted; True if none remain"""
        for player in self.active_players():
            if not player.submitted:
                return False

        return True

    def resolve_round(self):
        """Reveal outcomes and settle balances once all living players submit

        Require BETTING with all bets locked, otherwise return False. Compute
        profits with market bonuses, Double Down, and insurance, then settle
        Buyouts simultaneously using 25% of each target's positive pre-transfer
        profit, rounded down. Clamp balances at zero and eliminate bankrupt
        players. Enter GAME_OVER if at most one survives, otherwise RESULTS,
        and return True. Reuse the outcomes drawn at the start of the round
        """
        if self.phase != "BETTING":
            return False

        if not self.all_bets_submitted():
            return False

        # Hidden draws are shared by everyone, including Inside Information.
        self.winners = list(self._outcomes)
        players = self.active_players()
        profits = {
            player.rfid: player.round_profit(self.winners, self.market_bonuses)
            for player in players
        }
        transfers = {player.rfid: 0 for player in players}

        for target, owner in self.buyouts:
            amount = max(0, profits[target.rfid]) // 4
            transfers[target.rfid] -= amount
            transfers[owner.rfid] += amount

        # Settle simultaneously so turn/player order cannot change Buyouts.
        for player in players:
            player.balance = max(
                0,
                player.balance + profits[player.rfid] + transfers[player.rfid]
            )
            player.alive = player.balance > 0

        # Check if the game has ended
        if len(self.active_players()) <= 1:
            self.phase = "GAME_OVER"
        else:
            self.phase = "RESULTS"

        return True

    def get_winner(self):
        """Return the sole surviving Player after GAME_OVER, otherwise None

        A finished game in which everyone is bankrupt has no winner
        """
        if self.phase != "GAME_OVER":
            return None

        remaining = self.active_players()

        if len(remaining) == 1:
            return remaining[0]

        # No winner if everyone went bankrupt
        return None
