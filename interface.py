# LCD screens and controls for the Pico
import config
from game import Game
from card_registry import CARD_NAMES

# Hardware pins and the LCD address are in config.py


class Panel:
    """Drive the Pico's 20x4 LCD, navigation buttons, and encoder"""

    def __init__(self, reader):
        """Initialize the LCD, buttons, encoder, and card reader"""
        from machine import SoftI2C, Pin
        from time import sleep_ms
        from encoder import Encoder

        # Initialize card reader and button pin numbers from config.py
        self.card_reader = reader
        button_pins = config.TEAM_GPIOS + (
            config.NEXT_GPIO, config.BACK_GPIO, config.ENCODER_SW_GPIO
        )
        self.sleep = sleep_ms # Use sleep function from time module for delays in milliseconds

        # Initialize I2C for the LCD using the specified SDA and SCL GPIO pins in config.py
        sda = Pin(config.LCD_SDA_GPIO)
        scl = Pin(config.LCD_SCL_GPIO)
        self.i2c = SoftI2C(sda=sda, scl=scl, freq=100000)

        # Create list of Pin objects for the buttons using already read pin numbers from config.py
        self.buttons = []
        for pin in button_pins:
            self.buttons.append(Pin(pin, Pin.IN, Pin.PULL_UP))

        sleep_ms(50)

        # HD44780 / PCF8574: RS=P0, E=P2, backlight=P3, D4-D7=P4-P7
        for nibble in (0x30, 0x30, 0x30, 0x20):
            self.pulse(nibble)
            sleep_ms(5)

        for command in (0x28, 0x08, 0x01, 0x06, 0x0C):
            self.write(command)
            sleep_ms(2)

        # Set initial display state to blank
        self.rows = [None] * 4

        # Initialize encoder
        self.encoder = Encoder()

    def pulse(self, nibble):
        """Send one LCD nibble/control value with an enable pulse over I2C

        Data bits are already positioned in the upper four bits; preserve
        the supplied register-select bit and force the backlight on
        """
        value = nibble | 0x08
        self.i2c.writeto(config.LCD_ADDRESS, bytes((value, value | 0x04, value)))

    def write(self, value, data=0):
        """Send one LCD byte as high and low nibbles

        data=0 sends a command; data=1 sends a character code such as ord('A')
        """
        self.pulse((value & 0xF0) | data)
        self.pulse(((value << 4) & 0xF0) | data)

    def show(self, *lines):
        """Display up to four string lines, each padded or truncated to 20 chars

        Clear unspecified rows with spaces and redraw only rows whose text
        changed, reducing I2C traffic and unnecessary LCD updates
        """
        for row, position in enumerate((0x00, 0x40, 0x14, 0x54)):
            line = ''
            if row < len(lines):
                line = lines[row]

            line = (line + ' ' * 20)[:20]
            if self.rows[row] == line:
                continue

            self.write(0x80 | position)
            for character in line:
                self.write(ord(character), 1)

            self.rows[row] = line

    def begin_bet(self):
        """Discard buffered knob movement before opening a bet editor"""
        self.encoder.clear()

    def read_bet(self):
        """Wait for an editor button key or a nonzero signed knob-step count

        Return navigation keys as strings and rotation as an integer
        Card polling is disabled while reading bet-editor input
        """
        return self.read(rotation=True)

    def read_event(self):
        """Wait for a button key or ('card', uid) from the RFID reader

        Rotation is ignored; pressing the knob acts as Next ('n')
        """
        return self.read(cards=True)

    def read(self, rotation=False, cards=False):
        """Wait for input accepted by the current screen

        Return button keys after a stable press and release
        rotation=True returns signed knob steps for the bet editor
        cards=True returns ('card', uid) for registration and card screens
        Other menu pages still poll the reader to track card removal but
        discard taps, and the bet editor skips card polling
        """
        keys = ('1', '2', '3', '4', 'n', 'b', 'n')
        if not rotation:
            self.encoder.clear()

        while True:
            pressed = []
            for i, button in enumerate(self.buttons):
                if button.value() == 0:
                    pressed.append(i)

            if len(pressed) == 1:
                self.sleep(25)
                index = pressed[0]

                if self.buttons[index].value() == 0:
                    # Require a stable release so holding a button cannot repeat
                    while True:
                        while any(button.value() == 0 for button in self.buttons):
                            self.sleep(5)

                        self.sleep(25)
                        if all(button.value() == 1 for button in self.buttons):
                            self.encoder.clear()

                            return keys[index]

            steps = self.encoder.take()
            if rotation and steps:
                return steps

            # Keep removal detection alive on menu pages too. Only card-entry
            # screens consume taps; other screens discard them
            if not rotation:
                uid = self.card_reader.poll_card()
                if cards and uid is not None:
                    return ('card', uid)

            self.sleep(5)


def page(ui, *lines, sound=None):
    """Show a page, optionally play a sound once, and wait for Next or Back

    ui supplies show() and read(); lines are display strings. Return 'n' or
    'b', ignoring team-selection keys
    sound is a buzzer method to call after the screen appears, when supplied
    """
    ui.show(*lines)
    if sound is not None:
        sound()

    while True:
        key = ui.read()
        if key in ('n', 'b'):
            return key


def edit_bet(ui, game, player, team):
    """Interactively edit one team's wager, saving on Next or cancelling on Back

    team is a zero-based index in config.TEAM_NAMES. Keep the proposed amount
    local until save; clamp it between zero and the balance remaining after
    other bets. Each knob step adjusts by BET_STEP
    Return None on either save or cancel
    """
    amount = player.bets[team]
    maximum = player.balance - sum(player.bets) + amount
    ui.begin_bet()

    while True:
        ui.show('P{} {}'.format(player.id, config.TEAM_NAMES[team]),
                'Bet ${} / ${}'.format(amount, maximum),
                'Turn knob to adjust', 'Press:Save Back:Undo')

        key = ui.read_bet()

        if type(key) is int:
            amount = max(0, min(maximum, amount + key * config.BET_STEP))
        elif key == 'n':
            game.set_bet(player.rfid, team, amount)
            return
        elif key == 'b':
            return


def choose_player(ui, game, title, exclude=None, allow_submitted=False):
    """Return a living player identified by a card tap, or None on Back

    Exclude the supplied Player and, unless allow_submitted is True, players
    who have already submitted their bets
    """
    candidates = [
        p for p in game.active_players()
        if p is not exclude and (allow_submitted or not p.submitted)
    ]
    if not candidates:
        page(ui, 'No eligible player', 'Next to return')
        return None

    while True:
        ui.show(title, 'Tap player ID', 'Lift between taps', 'Back: Cancel')
        event = ui.read_event()
        if event == 'b':
            return None

        if isinstance(event, tuple) and event[0] == 'card':
            ui.buzzer.card_tap()
            player = game.get_player(event[1])
            if player in candidates:
                return player

            page(ui, 'Player unavailable', 'Next to try again')


def play_powerup(ui, game, player=None, card=None):
    """Confirm and apply a registered physical power-up card

    player is the affected Player and card is an already scanned UID,
    if available; the panel reads any additional cards needed
    Prompt for missing cards or players, a Buyout owner, or a bonus team
    Back cancels without using the card
    """
    if card is None:
        ui.show('Use a power-up', 'Tap power-up card', '', 'Back: Cancel')
        while True:
            event = ui.read_event()
            if event == 'b':
                return

            if isinstance(event, tuple) and event[0] == 'card':
                ui.buzzer.card_tap()
                card = event[1]
                break

    kind = game.cards.get(card)
    if kind not in CARD_NAMES:
        page(ui, 'Unknown card', 'Next to return')
        return

    if player is None:
        player = choose_player(ui, game, 'Choose affected P')
        if player is None:
            return

    recipient = None
    market = None

    if kind == 'BUYOUT':
        recipient = choose_player(
            ui, game, 'Who gets the money?',
            exclude=player, allow_submitted=True
        )
        if recipient is None:
            return
    elif kind == 'ODDS_MANIPULATION':
        ui.show(*['{}:{}'.format(i + 1, name) for i, name in enumerate(config.TEAM_NAMES)])
        key = ui.read()
        while key not in ('1', '2', '3', '4', 'b'):
            key = ui.read()

        if key == 'b':
            return

        market = int(key) - 1

    ui.show(
        CARD_NAMES[kind],
        config.TEAM_NAMES[market]
        if market is not None else 'Affects Player {}'.format(player.id),
        'Wins pay +10%' if market is not None else (
            'Pays Player {}'.format(recipient.id)
            if recipient else 'This round only'
        ),
        'N:Apply B:Cancel'
    )
    if ui.read() != 'n':
        return

    success = game.use_powerup(
        player.rfid, card,
        recipient_rfid=recipient.rfid if recipient else None,
        market=market
    )

    if success and kind == 'INSIDE_INFORMATION':
        worst = player.inside_information
        page(
            ui, 'Worst: ' + config.TEAM_NAMES[worst[0]],
            'All teams win (tie)' if all(game._outcomes) else (
                'Tied worst result' if len(worst) > 1 else 'Loses this round'
            ),
            'This round only', 'Next: Hide info'
        )
    else:
        page(ui, CARD_NAMES[kind], 'Applied' if success else 'Card unavailable',
             'Minimum ${}'.format(game.minimum_bet(player.rfid)), 'Next to return')


def take_turn(ui, game, player):
    """Run betting screens until this player successfully submits their turn

    The player has already tapped their ID card
    Allow editing, power-up taps, and bet review, then check the minimum
    and request confirmation before locking wagers through Game.submit_bets
    """

    game.first_turn_started = True

    while not player.submitted:
        needed = game.amount_to_minimum(player.rfid)
        total = sum(player.bets)
        if needed:
            bet_line = 'Bet ${} / min ${}'.format(total, game.minimum_bet(player.rfid))
        else:
            bet_line = 'Bet ${} - ready'.format(total)

        ui.show('P{}  Balance ${}'.format(player.id, player.balance),
                bet_line, '1-4:Team Tap:Powerup', 'Next:Done Back:Bets')
        key = ui.read_event()
        if isinstance(key, tuple) and key[0] == 'card':
            ui.buzzer.card_tap()
            play_powerup(ui, game, player=player, card=key[1])
            continue

        if key in ('1', '2', '3', '4'):
            edit_bet(ui, game, player, int(key)-1)
        elif key == 'b':
            page(ui, *['{} ${}'.format(config.TEAM_NAMES[i], amount)
                       for i, amount in enumerate(player.bets)])
        elif key == 'n':
            if game.amount_to_minimum(player.rfid):
                page(ui, 'Bet below minimum', 'Need ${} more'.format(game.amount_to_minimum(player.rfid)),
                     'Next to edit')
            else:
                if player.betting_leak:
                    if page(ui, 'Betting Leak active', 'Show everyone bets',
                            'before submitting!', 'N:Show bets B:Edit') == 'b':
                        continue

                    if page(ui, *['{} ${}'.format(config.TEAM_NAMES[i], amount)
                                 for i, amount in enumerate(player.bets)]) == 'b':
                        continue

                ui.show('Place ${} in bets?'.format(sum(player.bets)), '',
                        'Next: Confirm', 'Back: Keep editing')
                if ui.read() == 'n':
                    game.submit_bets(player.rfid)


def register_players(ui, game):
    """Collect player registrations until Next with 2+ players or a full roster

    Accept unique player-card taps through Game.add_player and keep existing
    registrations when revisiting the screen; six players finish immediately
    """
    message = ''

    while len(game.players) < 6:
        count = len(game.players)
        ui.show('Tap card to join',
                '{} players joined'.format(count), message,
                'Next: Start game' if count >= 2 else 'Need 2 to start')
        event = ui.read_event()

        if event == 'n':
            if count >= 2:
                return

            message = 'Need another player'
        elif isinstance(event, tuple) and event[0] == 'card':
            ui.buzzer.card_tap()
            player = game.add_player(event[1])
            if player:
                message = 'Player {} joined'.format(player.id)
            else:
                message = 'Power-up, not ID' if event[1] in game.cards else 'Already joined'
        elif event == 'b':
            message = 'Tap cards to join'


def identify_player(ui, game):
    """Wait for a living, unsubmitted player's card and return that Player

    Reject unknown IDs, eliminated players, and repeat
    turns. Registered power-up taps open the power-up flow before resuming
    identification. Return None on Back so the caller can navigate away
    """
    while True:
        ui.show('Ready for next turn', 'Tap card, then lift', '',
                'Back: Add players' if game.can_reopen_registration() else 'Back: View hints')
        event = ui.read_event()
        if event == 'b':
            return None

        if not isinstance(event, tuple) or event[0] != 'card':
            continue

        ui.buzzer.card_tap()
        if event[1] in game.cards:
            play_powerup(ui, game, card=event[1])
            continue

        player = game.get_player(event[1])

        if player is None:
            message = 'Card not registered'
        elif not player.alive:
            message = 'Player is out'
        elif player.submitted:
            message = 'Turn already taken'
        else:
            return player

        page(ui, message, 'Next to try again')


def setup_game(ui, game):
    """Run registration and show the team list until Next accepts the roster

    Back from the team list reopens registration with all joined players
    retained and the reader accepts additional player cards
    """
    while True:
        register_players(ui, game)
        if page(ui, *['{}: {}'.format(i+1, name)
                      for i, name in enumerate(config.TEAM_NAMES)]) == 'n':
            return


def round_intro(ui, game):
    """Show the round minimum and hints with Back/Next navigation

    Return True after Next from the hints, or False if Back successfully
    reopens first-round registration. When registration cannot reopen, Back
    from the intro shows the team list; Back from hints revisits the intro
    """
    while True:
        key = page(ui, 'Round {}'.format(game.round),
                   'Minimum ${}'.format(game.round_minimum()), 'Next: View hints',
                   'Back: Add players' if game.round == 1 else 'Back: Team list')

        if key == 'b':
            if game.reopen_registration():
                return False

            page(ui, *['{}: {}'.format(i+1, name)
                       for i, name in enumerate(config.TEAM_NAMES)])
            continue

        if page(ui, *game.current_hint_lines()) == 'n':
            return True


def show_results(ui, game):
    """Show resolved team outcomes and navigable pages of player balances

    Call after Game.resolve_round so match_results is available. Play the
    reveal melody once per invocation, after displaying outcomes; revisiting
    pages does not replay it. Show three balances per page, marking eliminated
    players OUT, and return after Next from the final page
    """
    results = []

    for team, won in enumerate(game.match_results()):
        if won:
            result = 'WON'
        else:
            result = 'LOST'

        results.append('{} {}'.format(config.TEAM_NAMES[team], result))

    screens = [results]
    # Three balances per page leave a row for navigation, including players 5/6
    balances = []

    for player in game.players:
        line = 'P{}: ${}'.format(player.id, player.balance)
        if not player.alive:
            line += ' OUT'

        balances.append(line)

    for start in range(0, len(balances), 3):
        rows = balances[start:start+3]
        screens.append(rows + [''] * (3 - len(rows)) + ['Next: Go Back: Prev'])

    index = 0
    revealed = False

    while index < len(screens):
        sound = None
        if not revealed:
            sound = ui.buzzer.market_reveal

        key = page(ui, *screens[index], sound=sound)
        revealed = True
        if key == 'b':
            index = max(0, index - 1)
        else:
            index += 1


def run_game(ui):
    """Play one complete game and return the finished Game object

    ui supplies the LCD, controls, buzzer, and physical card taps
    Take turns in card-tap order and handle setup, hints, betting, settlement,
    and results until at most one player survives, then show the winner
    """
    # Create new Game object
    game = Game()

    while game.phase != 'GAME_OVER': # While game is still active, continue to run the game loop
        
        if game.phase == 'SETUP':
            setup_game(ui, game)

        # Preserve the first scenario when navigating back to registration
        event = None
        if game.round == 0:
            event = game.event

        game.start_round(event)
        if not round_intro(ui, game):
            continue

        game.begin_betting()

        while not game.all_bets_submitted():
            player = identify_player(ui, game)

            if player is None:
                if game.reopen_registration():
                    break

                page(ui, *game.current_hint_lines())
                continue

            take_turn(ui, game, player)

        if game.phase == 'SETUP':
            continue

        game.resolve_round()
        show_results(ui, game)

    winner = game.get_winner()
    page(ui, 'Player {} wins!'.format(winner.id) if winner else 'Everyone is out!',
         'Game over', 'Next to continue')
    return game


def main():
    """Start the Pico hardware and offer replay after each game

    Initialize the LCD, buttons, RFID reader, encoder, and buzzer
    """
    # Import code to run buzzer and rfid reader
    from rfid import RC522
    from buzzer import Buzzer

    ui = Panel(RC522())
    ui.buzzer = Buzzer()

    # This try block lets me stop the game from the console using Ctrl+C, which was useful for testing and debugging
    try:
        while True:
            run_game(ui) # Run the game

            # After completing a game, ask the user if they want to play again or exit
            ui.show('Play again?', 'N:New game B:Exit')
            key = ui.read()
            while key not in ('n', 'b'): # Continually read input until the user presses next or back
                key = ui.read()

            if key == 'b': # If the user presses back, exit the game until next power on
                ui.show('Game finished')
                return
    except KeyboardInterrupt: # Interupt to stop the game from the console
        ui.show('Game stopped')
    finally:
        ui.buzzer.close()


if __name__ == '__main__':
    main()
