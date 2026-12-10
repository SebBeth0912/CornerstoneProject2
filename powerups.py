# Physical cards determine ownership; Game tracks consumed UIDs and transfers.
# Legacy restriction names remain available to older callers, outside the UI.
POWERUPS = {
    'DOUBLE_DOWN': 'SELF',
    'LOSS_INSURANCE': 'SELF',
    'INSIDE_INFORMATION': 'SELF',
    'RAISE_THE_STAKES': 'OTHER',
    'BUYOUT': 'OTHER',
    'BETTING_LEAK': 'OTHER',
    'ODDS_MANIPULATION': 'SELF',
    "ALL_IN": "OTHER",
    "DOUBLE_MINIMUM": "OTHER",
    "ONE_TEAM": "OTHER",
    "CLEAR_EFFECTS": "SELF",
}


def apply_powerup(player, card):
    """Apply a named power-up directly to a player's current-round flags

    Args:
        player: Player receiving the effect, including an attack's target
        card: Uppercase card name from POWERUPS, not a physical card UID

    Returns:
        True if applied; False for an unknown card, an ineligible player,
        a disallowed repeat, or a card requiring Game's round-level context

    Double Down, insurance, leak, and raised minimum cannot stack. Legacy
    CLEAR_EFFECTS removes betting restrictions and spends the self-card
    allowance. This helper does not track or consume physical card UIDs;
    normal gameplay should call Game.use_powerup instead
    """
    if card not in POWERUPS:
        return False

    if not player.alive or player.submitted:
        return False

    if card in ('INSIDE_INFORMATION', 'BUYOUT', 'ODDS_MANIPULATION'):
        # These need round-level context and are handled by Game.
        return False

    if card == 'DOUBLE_DOWN':
        if player.double_down:
            return False

        player.double_down = True
        return True

    if card == 'LOSS_INSURANCE':
        if player.loss_insurance:
            return False

        player.loss_insurance = True
        return True

    if card == 'BETTING_LEAK':
        if player.betting_leak:
            return False

        player.betting_leak = True
        return True

    if card == 'RAISE_THE_STAKES':
        if player.minimum_multiplier == 2:
            return False

        player.minimum_multiplier = 2
        return True

    if POWERUPS[card] == "SELF":
        if player.used_powerup:
            return False

        # Starter self card: remove all restrictions for this round
        player.forced_all_in = False
        player.minimum_multiplier = 1
        player.one_team_only = False
        player.used_powerup = True
        return True

    if card == "ALL_IN":
        player.forced_all_in = True
    elif card == "DOUBLE_MINIMUM":
        # Repeated cards do not keep doubling the minimum
        player.minimum_multiplier = 2
    elif card == "ONE_TEAM":
        # The player chooses the team before submitting their bets
        player.one_team_only = True

    # Attacks do not spend the affected player's self-card allowance
    return True
