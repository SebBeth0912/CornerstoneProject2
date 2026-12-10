"""Persistent physical power-up UIDs; no data is written to the cards."""

import json

REGISTRY_FILE = 'powerup_cards.json'

CARD_DECK = (
    ('DOUBLE_DOWN', 'Double Down', 2),
    ('LOSS_INSURANCE', 'Loss Insurance', 2),
    ('INSIDE_INFORMATION', 'Inside Information', 2),
    ('RAISE_THE_STAKES', 'Raise the Stakes', 2),
    ('BUYOUT', 'Buyout', 2),
    ('BETTING_LEAK', 'Betting Leak', 3),
    ('ODDS_MANIPULATION', 'Odds Manipulation', 2),
)
CARD_NAMES = {kind: name for kind, name, count in CARD_DECK}


def load_cards(path=REGISTRY_FILE):
    """Read and return the JSON mapping of physical UID strings to card types

    Args:
        path: Registry filename; defaults to powerup_cards.json

    Return an empty dictionary if the file is missing. Raise ValueError for
    malformed JSON or invalid entries, and propagate other file errors
    """
    try:
        with open(path) as source:
            cards = json.load(source)
    except OSError as error:
        if error.args[0] == 2:  # Missing file is a new, unregistered deck
            return {}

        raise

    if not isinstance(cards, dict):
        raise ValueError('Card registry must contain a UID-to-power-up mapping')

    for uid, kind in cards.items():
        if not isinstance(uid, str) or not uid or kind not in CARD_NAMES:
            raise ValueError('Invalid entry in card registry')

    return cards


def save_cards(cards, path=REGISTRY_FILE):
    """Save a UID-to-card-type dictionary by replacing the registry file

    Write JSON to path + '.tmp' first, then replace path so an interrupted
    write does not overwrite the previous complete registry. The caller
    supplies valid entries; serialization and file errors propagate
    """
    # Preserve the last complete file if power is lost while writing.
    import os

    temporary = path + '.tmp'
    with open(temporary, 'w') as destination:
        json.dump(cards, destination)

    replace = getattr(os, 'replace', os.rename)
    replace(temporary, path)


def register_cards(reader, path=REGISTRY_FILE, output=print, buzzer=None):
    """Guide card scans until each CARD_DECK type has its required copies

    Args:
        reader: Reader with wait_for_card(), which waits for tap and removal
        path: JSON registry to load and update after each accepted card
        output: Callable receiving progress messages; defaults to print
        buzzer: Optional object with card_tap() to acknowledge each scan

    Resume existing registrations, reject duplicate UIDs, and return the
    completed mapping. Ctrl+C interrupts the loop; prior saves remain
    """
    cards = load_cards(path)
    output('Tap and REMOVE each requested card. Ctrl+C pauses; progress is saved.')

    for kind, name, count in CARD_DECK:
        registered = sum(1 for value in cards.values() if value == kind)

        while registered < count:
            output('{}: tap card {} of {}'.format(name, registered + 1, count))
            uid = reader.wait_for_card()
            if buzzer is not None:
                buzzer.card_tap()

            if uid in cards:
                output(
                    'Already registered as {}. Try another card.'.format(
                        CARD_NAMES[cards[uid]]
                    )
                )
                continue

            cards[uid] = kind
            save_cards(cards, path)
            registered += 1
            output('Saved {} = {}'.format(uid, name))

    total = sum(count for kind, name, count in CARD_DECK)
    output('All {} power-up cards registered. Restart the game.'.format(total))
    return cards


def main():
    """Run guided card registration on the Pico with an optional buzzer

    Create the RC522 reader and always close an initialized buzzer on exit
    Interruptions and hardware or registry errors propagate to the caller
    """
    import config
    from rfid import RC522

    buzzer = None

    try:
        if config.USE_BUZZER:
            from buzzer import Buzzer

            buzzer = Buzzer()

        register_cards(RC522(), buzzer=buzzer)
    finally:
        if buzzer is not None:
            buzzer.close()


if __name__ == '__main__':
    main()
