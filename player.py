import config


class Player:
    def __init__(self, player_id, rfid):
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

    def set_bet(self, team, amount):
        if not self.alive or self.submitted:
            return False
        if team < 0 or team > 3 or amount < 0:
            return False

        # Replace this team's old bet when checking the total.
        total = sum(self.bets) - self.bets[team] + amount
        if total > self.balance:
            return False
        self.bets[team] = amount
        return True

    def required_bet(self, round_minimum):
        if self.forced_all_in:
            return self.balance
        minimum = round_minimum * self.minimum_multiplier
        return min(minimum, self.balance)

    def submit_bets(self, round_minimum):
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

    def apply_results(self, winners):
        # Bets are not deducted earlier. Only the profit or loss is added here.
        for team in range(4):
            if winners[team]:
                self.balance += self.bets[team]
            else:
                self.balance -= self.bets[team]
        if self.balance <= 0:
            self.balance = 0
            self.alive = False

    def reset_round(self):
        self.bets = [0, 0, 0, 0]
        self.submitted = False
        self.used_powerup = False
        self.forced_all_in = False
        self.minimum_multiplier = 1
        self.one_team_only = False
