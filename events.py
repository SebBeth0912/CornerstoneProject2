import random

# Each hint has four lines, with no more than 20 characters per line.
# Win chances are in TEAM_NAMES order: Tigers, Sharks, Eagles, Bulls.
# Use percentages from 0 (always loses) to 100 (always wins).
# These are fictional game scenarios, not real sports predictions.
EVENTS = [
    {"hint": ["Tigers in top form.", "Sharks skip training",
              "Eagles well rested.", "Bulls face rivals."],
     "chances": [75, 25, 70, 40]},
    {"hint": ["Tigers lose captain.", "Sharks train hard.",
              "Eagles travel far.", "Bulls play at home."],
     "chances": [25, 70, 40, 75]},
    {"hint": ["Tigers play at home.", "Sharks on a streak.",
              "Eagles miss striker.", "Bulls look tired."],
     "chances": [75, 80, 25, 35]},
    {"hint": ["Tigers face leaders.", "Sharks lose coach.",
              "Eagles train hard.", "Bulls recover well."],
     "chances": [20, 30, 70, 65]},
    {"hint": ["Tigers well rested.", "Sharks travel far.",
              "Eagles face leaders.", "Bulls in top form."],
     "chances": [70, 40, 20, 75]},
    {"hint": ["Tigers look tired.", "Sharks play at home.",
              "Eagles on a streak.", "Bulls lose captain."],
     "chances": [35, 75, 80, 25]},
]


def roll_results(event):
    winners = []
    for chance in event["chances"]:
        roll = random.randint(1, 100)
        winners.append(roll <= chance)
    return winners


class EventDeck:
    def __init__(self):
        self.remaining = []

    def next_event(self):
        # Use every scenario once before refilling the deck.
        if len(self.remaining) == 0:
            self.remaining = list(EVENTS)
        event = random.choice(self.remaining)
        self.remaining.remove(event)
        return event
