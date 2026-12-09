
from player import Player
import config
from events import EventDeck, roll_results
from powerups import apply_powerup


class Game:
    def __init__(self):
        self.players = []
        self.round = 0
        self.phase = "SETUP"
        self.event = None
        self.event_deck = EventDeck()
        self.winners = None

    def add_player(self, rfid):
        if self.phase != "SETUP" or len(self.players) >= 6:
            return None

        # Prevent duplicate RFID registrations
        if self.get_player(rfid) is not None:
            return None

        player_id = len(self.players) + 1
        player = Player(player_id, rfid)

        self.players.append(player)
        return player

    def can_reopen_registration(self):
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
        if not self.can_reopen_registration():
            return False
        self.phase = 'SETUP'
        self.round = 0
        return True

    def get_player(self, rfid):
        for player in self.players:
            if player.rfid == rfid:
                return player

        return None

    def active_players(self):
        active = []
        for player in self.players:
            if player.alive:
                active.append(player)
        return active

    def start_round(self, event=None):
        if self.phase not in ("SETUP", "RESULTS"):
            return False

        if len(self.active_players()) < 2:
            return False

        if event is None:
            event = self.event_deck.next_event()
        self.event = event
        self.winners = None
        self.round += 1

        for player in self.active_players():
            player.reset_round()

        self.phase = "HINT"
        return True

    def current_hint_lines(self):
        if self.event is None:
            return None
        return self.event["hint"]

    def match_results(self):
        # Keep match results hidden until betting is finished
        if self.phase not in ("RESULTS", "GAME_OVER"):
            return None
        return self.winners

    def begin_betting(self):
        if self.phase != "HINT":
            return False

        self.phase = "BETTING"
        return True

    def set_bet(self, rfid, team, amount):
        if self.phase != "BETTING":
            return False

        player = self.get_player(rfid)

        if player is None:
            return False

        return player.set_bet(team, amount)

    def round_minimum(self):
        # Total bet required this round; zero before round one
        if self.round == 0:
            return 0
        return config.STARTING_MINIMUM + (self.round - 1) * config.MINIMUM_INCREASE

    def minimum_bet(self, rfid):
        # A player never has to bet more than their balance
        player = self.get_player(rfid)
        if player is None or not player.alive:
            return None
        return player.required_bet(self.round_minimum())

    def use_powerup(self, rfid, card):
        # rfid belongs to the player receiving the effect, not the attacker
        if self.phase not in ("HINT", "BETTING"):
            return False
        player = self.get_player(rfid)
        if player is None:
            return False
        return apply_powerup(player, card)

    def amount_to_minimum(self, rfid):
        # Extra money the player needs to bet before submitting
        minimum = self.minimum_bet(rfid)
        if minimum is None:
            return None
        return max(0, minimum - sum(self.get_player(rfid).bets))

    def submit_bets(self, rfid):
        if self.phase != "BETTING":
            return False

        player = self.get_player(rfid)

        if player is None:
            return False

        return player.submit_bets(self.round_minimum())

    def all_bets_submitted(self):
        for player in self.active_players():
            if not player.submitted:
                return False

        return True

    def resolve_round(self):
        if self.phase != "BETTING":
            return False

        if not self.all_bets_submitted():
            return False

        # Roll once, after all bets are submitted. Everyone shares the results
        self.winners = roll_results(self.event)

        for player in self.active_players():
            player.apply_results(self.winners)

        # Check if the game has ended
        if len(self.active_players()) <= 1:
            self.phase = "GAME_OVER"
        else:
            self.phase = "RESULTS"

        return True

    def get_winner(self):
        if self.phase != "GAME_OVER":
            return None

        remaining = self.active_players()

        if len(remaining) == 1:
            return remaining[0]

        # No winner if everyone went bankrupt
        return None
