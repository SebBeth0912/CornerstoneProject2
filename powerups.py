# Player effects for the printed cards
# Game handles card UIDs, inside information, Buyouts, and market bonuses


def apply_powerup(player, card):
    """Apply a named power-up directly to a player's current-round flags

    Args:
        player: Player receiving the effect, including an attack's target
        card: Uppercase card type resolved by Game from a registered UID

    Returns:
        True if applied; False for an unknown card, an ineligible player,
        a disallowed repeat, or a card requiring Game's round-level context

    Double Down, insurance, leak, and raised minimum cannot stack
    Game.use_powerup checks the registered physical card UID
    """
    if not player.alive or player.submitted:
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

    return False
