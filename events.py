import random

# Each hint has four lines, with no more than 20 characters per line
# Win chances are in TEAM_NAMES order: Tigers, Sharks, Eagles, Bulls
# Use percentages from 0 (always loses) to 100 (always wins)
# These are fictional game scenarios, not real sports predictions
EVENTS = [
    {
        "hint": [
            "Tigers in top form.",
            "Sharks skip training",
            "Eagles well rested.",
            "Bulls face rivals.",
        ],
        "chances": [75, 25, 70, 40]
    },
    {
        "hint": [
            "Tigers lose captain.",
            "Sharks train hard.",
            "Eagles travel far.",
            "Bulls play at home.",
        ],
        "chances": [25, 70, 40, 75]
    },
    {
        "hint": [
            "Tigers play at home.",
            "Sharks on a streak.",
            "Eagles miss striker.",
            "Bulls look tired.",
        ],
        "chances": [75, 80, 25, 35]
    },
    {
        "hint": [
            "Tigers face leaders.",
            "Sharks lose coach.",
            "Eagles train hard.",
            "Bulls recover well.",
        ],
        "chances": [20, 30, 70, 65]
    },
    {
        "hint": [
            "Tigers well rested.",
            "Sharks travel far.",
            "Eagles face leaders.",
            "Bulls in top form.",
        ],
        "chances": [70, 40, 20, 75]
    },
    {
        "hint": [
            "Tigers look tired.",
            "Sharks play at home.",
            "Eagles on a streak.",
            "Bulls lose captain.",
        ],
        "chances": [35, 75, 80, 25]
    },
    {
        "hint": [
            "Tigers star returns.",
            "Sharks miss keeper.",
            "Eagles face rivals.",
            "Bulls train hard.",
        ],
        "chances": [80, 25, 40, 70]
    },
    {
        "hint": [
            "Tigers miss striker.",
            "Sharks fans roar.",
            "Eagles gain coach.",
            "Bulls travel far.",
        ],
        "chances": [25, 75, 65, 40]
    },
    {
        "hint": [
            "Tigers short bench.",
            "Sharks look tired.",
            "Eagles fans roar.",
            "Bulls star returns.",
        ],
        "chances": [30, 35, 75, 80]
    },
    {
        "hint": [
            "Tigers gain coach.",
            "Sharks recover well.",
            "Eagles miss keeper.",
            "Bulls face leaders.",
        ],
        "chances": [65, 65, 25, 20]
    },
]


def roll_results(event):
    """Return independently drawn win/loss booleans in team order

    event['chances'] contains win percentages from 0 to 100. Draw an integer
    from 1 to 100 per entry; the team wins when the draw is at most its chance
    Each call draws fresh results, so Game stores one draw for the round
    """
    winners = []
    for chance in event["chances"]:
        roll = random.randint(1, 100)
        winners.append(roll <= chance)

    return winners


class EventDeck:
    """Draw random scenarios without repeats until the available deck is used"""

    def __init__(self):
        """Create an empty draw pile that fills from EVENTS on its first draw"""
        self.remaining = []

    def next_event(self):
        """Remove and return a random event, refilling from EVENTS when empty

        Return the original event dictionary, containing hint lines and win
        chances; callers should treat it as shared scenario data
        """
        # Use every scenario once before refilling the deck
        if len(self.remaining) == 0:
            self.remaining = list(EVENTS)

        event = random.choice(self.remaining)
        self.remaining.remove(event)
        return event
