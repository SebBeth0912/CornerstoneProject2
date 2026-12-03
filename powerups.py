# Physical cards handle ownership. No attacker or card inventory is recorded.
# Add the real RFID card IDs here later, or pass these names directly for now.
POWERUPS = {
    "ALL_IN": "OTHER",
    "DOUBLE_MINIMUM": "OTHER",
    "ONE_TEAM": "OTHER",
    "CLEAR_EFFECTS": "SELF",
}


def apply_powerup(player, card):
    if card not in POWERUPS:
        return False
    if not player.alive or player.submitted:
        return False

    if POWERUPS[card] == "SELF":
        if player.used_powerup:
            return False
        # Starter self card: remove all restrictions for this round.
        player.forced_all_in = False
        player.minimum_multiplier = 1
        player.one_team_only = False
        player.used_powerup = True
        return True

    if card == "ALL_IN":
        player.forced_all_in = True
    elif card == "DOUBLE_MINIMUM":
        # Repeated cards do not keep doubling the minimum.
        player.minimum_multiplier = 2
    elif card == "ONE_TEAM":
        # The player chooses the team before submitting their bets.
        player.one_team_only = True

    # Attacks do not spend the affected player's self-card allowance.
    return True
