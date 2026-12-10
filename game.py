from player import Player
import config
from events import EventDeck, roll_results
from powerups import apply_powerup
from card_registry import load_cards


class Game:
    """Coordinate players, round phases, physical power-ups, and settlement"""

    def __init__(self, cards=None):
        """Create an empty game in SETUP with fresh per-game card usage

        cards is an optional UID-to-power-up mapping, copied when supplied
        If omitted, load the on-disk registry; registry errors propagate
        Round outcomes remain hidden until betting has been resolved
        """
        self.players = []

        self.round = 0
        self.phase = "SETUP"
        self.event = None
        self.event_deck = EventDeck()
        self.winners = None

        self.cards = load_cards() if cards is None else dict(cards)
        self.used_cards = set()
        self.buyouts = []
        self.market_bonuses = [0, 0, 0, 0]
        self._outcomes = None
        self.powerups_played = False

    def add_player(self, rfid):
        """Register a unique player card during SETUP and return its Player

        Assign the next player number and starting balance. Return None if
        setup has ended, six players already joined, the UID is registered
        as a power-up, or the player card has already joined
        """
        if self.phase != "SETUP" or len(self.players) >= 6 or rfid in self.cards:
            return None

        # Prevent duplicate RFID registrations
        if self.get_player(rfid) is not None:
            return None

        player_id = len(self.players) + 1
        player = Player(player_id, rfid)

        self.players.append(player)
        return player

    def can_reopen_registration(self):
        """Return whether first-round registration can currently be reopened

        Require HINT or BETTING in round one, no successful power-ups, no
        submitted players, and all current bets equal to zero
        """
        if self.powerups_played:
            return False

        if self.round != 1 or self.phase not in ('HINT', 'BETTING'):
            return False

        for player in self.players:
            if player.submitted:
                return False

            for amount in player.bets:
                if amount != 0:
                    return False

        return True

    def reopen_registration(self):
        """Return to SETUP and round zero if allowed; report success as a bool

        Preserve the roster and current scenario so the interface can add
        players and reuse that scenario when restarting the first round
        """
        if not self.can_reopen_registration():
            return False

        self.phase = 'SETUP'
        self.round = 0
        return True

    def get_player(self, rfid):
        """Return the Player matching a physical/simulated UID, or None"""
        for player in self.players:
            if player.rfid == rfid:
                return player

        return None

    def active_players(self):
        """Return a new list of living Player objects in registration order"""
        active = []
        for player in self.players:
            if player.alive:
                active.append(player)

        return active

    def start_round(self, event=None):
        """Initialize the next round, enter HINT, and return True on success

        Args:
            event: Optional scenario dictionary with 'hint' and 'chances';
                when omitted, draw one from the event deck

        Require SETUP or RESULTS and at least two living players. Clear their
        round state, Buyouts, and market bonuses, increment the round, and
        draw hidden outcomes once. Used physical UIDs remain spent. Return
        False when the phase or number of living players prevents starting
        """
        if self.phase not in ("SETUP", "RESULTS"):
            return False

        if len(self.active_players()) < 2:
            return False

        if event is None:
            event = self.event_deck.next_event()

        self.event = event
        self.winners = None
        self.round += 1

        self.buyouts = []
        self.market_bonuses = [0, 0, 0, 0]
        self._outcomes = roll_results(self.event)
        self.powerups_played = False

        for player in self.active_players():
            player.reset_round()

        self.phase = "HINT"
        return True

    def current_hint_lines(self):
        """Return the current scenario's hint lines, or None before selection"""
        if self.event is None:
            return None

        return self.event["hint"]

    def match_results(self):
        """Return team-order win/loss booleans after resolution, else None

        Only RESULTS and GAME_OVER expose the stored public winners list
        """
        # Keep match results hidden until betting is finished
        if self.phase not in ("RESULTS", "GAME_OVER"):
            return None

        return self.winners

    def begin_betting(self):
        """Move from HINT to BETTING; return False if in any other phase"""
        if self.phase != "HINT":
            return False

        self.phase = "BETTING"
        return True

    def set_bet(self, rfid, team, amount):
        """Replace a player's team wager during BETTING; return success as bool

        rfid identifies the player, team is an integer index from 0 to 3,
        and amount is the replacement wager, not an increment. Return False
        for the wrong phase, an unknown player, or Player.set_bet rejection
        """
        if self.phase != "BETTING":
            return False

        player = self.get_player(rfid)

        if player is None:
            return False

        return player.set_bet(team, amount)

    def round_minimum(self):
        """Return the round's base minimum total wager, or zero before round one

        Start at config.STARTING_MINIMUM and add config.MINIMUM_INCREASE
        for each subsequent round, before individual player restrictions
        """
        # Total bet required this round; zero before round one
        if self.round == 0:
            return 0

        return config.STARTING_MINIMUM + (self.round - 1) * config.MINIMUM_INCREASE

    def minimum_bet(self, rfid):
        """Return a player's required total wager after effects and balance cap

        Return None if the UID is unknown or the player is eliminated
        """
        # A player never has to bet more than their balance
        player = self.get_player(rfid)
        if player is None or not player.alive:
            return None

        return player.required_bet(self.round_minimum())

    def use_powerup(self, rfid, card, recipient_rfid=None, market=None):
        """Apply a power-up during HINT/BETTING and report success as a bool

        Args:
            rfid: UID of the player receiving the effect, including attacks
            card: Registered physical UID or uppercase power-up name
            recipient_rfid: Another living player's UID for Buyout proceeds;
                that recipient may already have submitted
            market: Integer team index 0-3, required for Odds Manipulation

        The affected player must be alive and unsubmitted. Reject used UIDs,
        invalid choices, and nonstacking repeat effects. On success, consume
        a physical UID for this game and prevent reopening registration
        Named cards bypass UID usage tracking for simulation/legacy callers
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

        uid = card if card in self.cards else None
        if uid is not None:
            if uid in self.used_cards:
                return False

            card = self.cards[uid]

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

        self.powerups_played = True
        if uid is not None:
            self.used_cards.add(uid)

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
