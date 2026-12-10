import random

# Each hint has four lines, with no more than 20 characters per line to fit on LCD
# Win chances are in TEAM_NAMES order: Tigers, Dolphins, Eagles, Lions
# Win chances represented as percentages from 0 (always loses) to 100 (always wins)
EVENTS = [
    {
        "hint": [
            "Tigers in top form.",
            "Dolphins skip drills",
            "Eagles well rested.",
            "Lions face rivals.",
        ],
        "chances": [75, 25, 70, 40]
    },
    {
        "hint": [
            "Tigers lose captain.",
            "Dolphins train hard.",
            "Eagles travel far.",
            "Lions play at home.",
        ],
        "chances": [25, 70, 40, 75]
    },
    {
        "hint": [
            "Tigers play at home.",
            "Dolphins on a streak",
            "Eagles miss striker.",
            "Lions look tired.",
        ],
        "chances": [75, 80, 25, 35]
    },
    {
        "hint": [
            "Tigers face leaders.",
            "Dolphins lose coach.",
            "Eagles train hard.",
            "Lions recover well.",
        ],
        "chances": [20, 30, 70, 65]
    },
    {
        "hint": [
            "Tigers well rested.",
            "Dolphins travel far.",
            "Eagles face leaders.",
            "Lions in top form.",
        ],
        "chances": [70, 40, 20, 75]
    },
    {
        "hint": [
            "Tigers look tired.",
            "Dolphins at home.",
            "Eagles on a streak.",
            "Lions lose captain.",
        ],
        "chances": [35, 75, 80, 25]
    },
    {
        "hint": [
            "Tigers star returns.",
            "Dolphins miss keeper",
            "Eagles face rivals.",
            "Lions train hard.",
        ],
        "chances": [80, 25, 40, 70]
    },
    {
        "hint": [
            "Tigers miss striker.",
            "Dolphins fans roar.",
            "Eagles gain coach.",
            "Lions travel far.",
        ],
        "chances": [25, 75, 65, 40]
    },
    {
        "hint": [
            "Tigers short bench.",
            "Dolphins look tired.",
            "Eagles fans roar.",
            "Lions star returns.",
        ],
        "chances": [30, 35, 75, 80]
    },
    {
        "hint": [
            "Tigers gain coach.",
            "Dolphins recovered.",
            "Eagles miss keeper.",
            "Lions face leaders.",
        ],
        "chances": [65, 65, 25, 20]
    },
]


def roll_results(event):
    """Return boolean for each win/loss in team order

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
