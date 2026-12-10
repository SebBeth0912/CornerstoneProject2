# Screens and controls for the computer and Pico
import config
from game import Game
from card_registry import CARD_DECK, CARD_NAMES

# All hardware pins and bus settings are in config.py


class Console:
    """Provide text output and keyboard input on PC or Pico USB serial"""

    def read_event(self, reader=None):
        """Wait for a navigation key or an optional RFID card event

        Return '1'-'4', 'n', or 'b', or ('card', uid) when the supplied reader
        detects a new tap. Without a reader, use line-based read(). With a
        reader, poll stdin and RFID together using select.poll on the Pico
        Pressing q raises KeyboardInterrupt
        """
        if reader is None:
            return self.read()

        import select
        import sys
        import time

        poll = select.poll()
        poll.register(sys.stdin, select.POLLIN)
        print('Tap a card, 1-4=Select, n=Next, b=Back, q=Quit')

        while True:
            if poll.poll(0):
                key = sys.stdin.read(1).lower()
                if key == 'q':
                    raise KeyboardInterrupt

                if key in ('1', '2', '3', '4', 'n', 'b'):
                    return key

            uid = reader.poll_card()
            if uid is not None:
                return ('card', uid)

            time.sleep(0.01)

    def show(self, *lines):
        """Print string lines as one screen, preceded by a blank line"""
        print('\n' + '\n'.join(lines))

    def read(self):
        """Prompt until a valid line of keyboard input is entered

        Strip whitespace, normalize case, and return '1'-'4', 'n', or 'b'
        q raises KeyboardInterrupt; input's EOFError propagates to the caller
        """
        while True:
            key = input('[1-4, n=Next, b=Back, q=Quit] ').strip().lower()
            if key == 'q':
                raise KeyboardInterrupt

            if key in ('1', '2', '3', '4', 'n', 'b'):
                return key


class Panel:
    """Drive the Pico's 20x4 LCD, navigation buttons, and optional rotary knob"""

    def __init__(self, buttons=True):
        """Initialize the LCD and, optionally, buttons and the rotary encoder

        buttons=False creates a display-only panel. Otherwise enable the
        encoder when config.USE_ENCODER is set. Use configured hardware I2C
        or SoftI2C, pull-up inputs, and the HD44780/PCF8574 LCD mapping
        Requires MicroPython. Raise ValueError for invalid/conflicting GPIO
        assignments or an LCD missing at the configured I2C address
        """
        from machine import I2C, SoftI2C, Pin
        from time import sleep_ms

        pins = (config.LCD_SDA_GPIO, config.LCD_SCL_GPIO)
        if buttons:
            if len(config.TEAM_GPIOS) != 4:
                raise ValueError('Set four team button GP numbers')

            pins += tuple(config.TEAM_GPIOS) + (config.NEXT_GPIO, config.BACK_GPIO)

        button_pins = pins[2:]
        self.encoder = None
        self.has_encoder = buttons and config.USE_ENCODER
        if self.has_encoder:
            pins += (config.ENCODER_CLK_GPIO, config.ENCODER_DT_GPIO, config.ENCODER_SW_GPIO)
            button_pins += (config.ENCODER_SW_GPIO,)

        for pin in pins:
            if type(pin) is not int or not 0 <= pin <= 28:
                raise ValueError('Set valid LCD, button and encoder GP numbers in config.py')

        if len(set(pins)) != len(pins):
            raise ValueError('Each LCD/button/encoder GPIO must be different')

        if config.USE_RFID:
            rfid_pins = (config.RFID_SCK_GPIO, config.RFID_MOSI_GPIO,
                         config.RFID_MISO_GPIO, config.RFID_CS_GPIO, config.RFID_RST_GPIO)
            for pin in pins:
                if pin in rfid_pins:
                    raise ValueError('Panel and RFID GPIO assignments overlap')

        self.sleep = sleep_ms
        sda = Pin(config.LCD_SDA_GPIO)
        scl = Pin(config.LCD_SCL_GPIO)
        if config.LCD_I2C_BUS is None:
            self.i2c = SoftI2C(sda=sda, scl=scl, freq=100000)
        else:
            self.i2c = I2C(config.LCD_I2C_BUS, sda=sda, scl=scl, freq=100000)

        if config.LCD_ADDRESS not in self.i2c.scan():
            raise ValueError('LCD not found; check address and wiring')

        self.buttons = []
        for pin in button_pins:
            self.buttons.append(Pin(pin, Pin.IN, Pin.PULL_UP))

        # HD44780 / PCF8574: RS=P0, E=P2, backlight=P3, D4-D7=P4-P7
        sleep_ms(50)
        for nibble in (0x30, 0x30, 0x30, 0x20):
            self.pulse(nibble)
            sleep_ms(5)

        for command in (0x28, 0x08, 0x01, 0x06, 0x0C):
            self.write(command)
            sleep_ms(2)

        self.rows = [None] * 4
        if self.has_encoder:
            from encoder import Encoder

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
        if self.encoder:
            self.encoder.clear()

    def read_bet(self):
        """Wait for an editor button key or a nonzero signed knob-step count

        Return navigation keys as strings and rotation as an integer
        Card polling is disabled while reading bet-editor input
        """
        return self.read(rotation=True)

    def read_event(self, reader=None):
        """Wait for a button key or ('card', uid) from an optional RFID reader

        Rotation is ignored; pressing the knob acts as Next ('n')
        """
        return self.read(reader=reader)

    def read(self, rotation=False, reader=None):
        """Wait for a debounced button, optional rotation, or optional card tap

        Args:
            rotation: Return signed integer knob steps when True; otherwise
                discard turns and process card polling
            reader: Optional RFID reader whose new taps should be returned

        Return '1'-'4', 'n', or 'b' after a stable button press and release
        The knob switch maps to 'n'. With rotation=False and reader supplied,
        also return ('card', uid). A stored self.card_reader is polled for
        removal tracking when no reader is supplied, but its taps are ignored
        This loop blocks until an accepted event occurs
        """
        keys = ('1', '2', '3', '4', 'n', 'b', 'n')
        if self.encoder and not rotation:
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
                            if self.encoder:
                                self.encoder.clear()

                            return keys[index]

            if self.encoder:
                steps = self.encoder.take()
                if rotation and steps:
                    return steps

            # Keep removal detection alive on menu pages too. Only card-entry
            # screens consume taps; other screens discard them
            card_reader = reader or getattr(self, 'card_reader', None)
            if card_reader is not None and not rotation:
                uid = card_reader.poll_card()
                if reader is not None and uid is not None:
                    return ('card', uid)

            self.sleep(5)


def play_sound(ui, effect):
    """Call the named sound method on ui.buzzer if a buzzer is attached

    effect is a Buzzer method name such as 'card_tap' or 'market_reveal'
    Playback blocks for its duration; an absent buzzer makes this a no-op
    """
    buzzer = getattr(ui, 'buzzer', None)
    if buzzer is not None:
        getattr(buzzer, effect)()


def page(ui, *lines, sound=None):
    """Show a page, optionally play a sound once, and wait for Next or Back

    ui supplies show() and read(); lines are display strings. Return 'n' or
    'b', ignoring team-selection keys. sound names an optional buzzer effect,
    played after the screen appears
    """
    ui.show(*lines)
    if sound is not None:
        play_sound(ui, sound)

    while True:
        key = ui.read()
        if key in ('n', 'b'):
            return key


def edit_bet(ui, game, player, team):
    """Interactively edit one team's wager, saving on Next or cancelling on Back

    team is a zero-based index in config.TEAM_NAMES. Keep the proposed amount
    local until save; clamp it between zero and the balance remaining after
    other bets. Support knob steps and button shortcuts for adding/subtracting
    BET_STEP, betting the maximum, or clearing. Return None on either exit
    """
    amount = player.bets[team]
    maximum = player.balance - sum(player.bets) + amount
    if hasattr(ui, 'begin_bet'):
        ui.begin_bet()

    read = getattr(ui, 'read_bet', ui.read)

    while True:
        if getattr(ui, 'has_encoder', False):
            ui.show('P{} {}'.format(player.id, config.TEAM_NAMES[team]),
                    'Bet ${} / ${}'.format(amount, maximum),
                    'Turn knob to adjust', 'Press:Save Back:Undo')
        else:
            ui.show('P{} {}'.format(player.id, config.TEAM_NAMES[team]),
                    'Bet ${} / ${}'.format(amount, maximum),
                    '1:+{} 2:-{}'.format(config.BET_STEP, config.BET_STEP),
                    '3:Max 4:0 N:OK B:Undo')

        key = read()

        if type(key) is int:
            amount = max(0, min(maximum, amount + key * config.BET_STEP))
        elif key == '1':
            amount = min(maximum, amount + config.BET_STEP)
        elif key == '2':
            amount = max(0, amount - config.BET_STEP)
        elif key == '3':
            amount = maximum
        elif key == '4':
            amount = 0
        elif key == 'n':
            game.set_bet(player.rfid, team, amount)
            return
        elif key == 'b':
            return


def choose_player(ui, game, reader, title, exclude=None, allow_submitted=False):
    """Select and return an eligible living Player, or None if cancelled

    Args:
        ui: Screen and input interface
        game: Game providing the roster
        reader: RFID reader, or None to choose from a keyboard/button menu
        title: Heading shown on the selection screen
        exclude: Optional Player object to leave out of the choices
        allow_submitted: Include players whose turns are already locked

    Show a notice and return None if no candidates exist. Reject scanned
    IDs outside the eligible list and keep prompting until selected or Back
    """
    candidates = [
        p for p in game.active_players()
        if p is not exclude and (allow_submitted or not p.submitted)
    ]
    if not candidates:
        page(ui, 'No eligible player', 'Next to return')
        return None

    index = 0

    while True:
        if reader is not None:
            ui.show(title, 'Tap player ID', 'Lift between taps', 'Back: Cancel')
            event = ui.read_event(reader)
            if event == 'b':
                return None

            if isinstance(event, tuple) and event[0] == 'card':
                play_sound(ui, 'card_tap')
                player = game.get_player(event[1])
                if player in candidates:
                    return player

                page(ui, 'Player unavailable', 'Next to try again')
        else:
            ui.show(title, 'Player {}'.format(candidates[index].id),
                    '1:Prev 2:Next player', 'N:Select B:Cancel')
            key = ui.read()
            if key == 'b':
                return None

            if key == 'n':
                return candidates[index]

            if key in ('1', '2'):
                index = (index + (1 if key == '2' else -1)) % len(candidates)


def play_powerup(ui, game, player=None, card=None, reader=None):
    """Guide power-up selection and confirmation, then apply it through Game

    Args:
        ui: Screen/input interface with an optional buzzer
        game: Game holding card registrations and current-round state
        player: Affected Player; prompt for one when omitted
        card: Preselected UID or simulated card type; prompt when omitted
        reader: RFID reader, or None for simulated card/player menus

    Reject unknown or spent cards. Ask for a Buyout recipient or an Odds
    Manipulation team when needed. Back cancels without consuming a card;
    only a confirmed successful application spends a physical UID. Display
    the result or private Inside Information, then return None
    """
    if card is None:
        if reader is not None:
            ui.show('Use a power-up', 'Tap power-up card', '', 'Back: Cancel')

            while True:
                event = ui.read_event(reader)
                if event == 'b':
                    return

                if isinstance(event, tuple) and event[0] == 'card':
                    play_sound(ui, 'card_tap')
                    card = event[1]
                    break
        else:
            index = 0

            while True:
                ui.show('Choose power-up', CARD_DECK[index][1],
                        '1:Prev 2:Next card', 'N:Select B:Cancel')
                key = ui.read()
                if key == 'b':
                    return

                if key == 'n':
                    card = CARD_DECK[index][0]
                    break

                if key in ('1', '2'):
                    index = (index + (1 if key == '2' else -1)) % len(CARD_DECK)

    kind = game.cards.get(card) if reader is not None else game.cards.get(card, card)
    if kind not in CARD_NAMES or card in game.used_cards:
        page(ui, 'Unknown / used card', 'Next to return')
        return

    if player is None:
        player = choose_player(ui, game, reader, 'Choose affected P')
        if player is None:
            return

    recipient = None
    market = None

    if kind == 'BUYOUT':
        recipient = choose_player(
            ui, game, reader, 'Who gets the money?',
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


def extras(ui, game, player, reader=None):
    """Run a player's review, power-up, and clear-all-bets menu

    reader enables physical card input for power-ups; None uses simulation
    Clear bets through Game.set_bet. Next or Back closes the menu
    """
    while True:
        ui.show('P{} options'.format(player.id), '1:Review 2:Power-up',
                '3:Clear all bets', 'N/B:Return')
        key = ui.read()
        if key in ('n', 'b'):
            return

        if key == '1':
            lines = []
            for team, amount in enumerate(player.bets):
                lines.append('{} ${}'.format(config.TEAM_NAMES[team], amount))

            page(ui, *lines)
        elif key == '3':
            for team in range(4):
                game.set_bet(player.rfid, team, 0)
        elif key == '2':
            play_powerup(ui, game, player, reader=reader)


def take_turn(ui, game, player, identified=False, reader=None):
    """Run betting screens until this player successfully submits their turn

    identified skips the pass-to-player screen after an RFID identification
    reader enables power-up taps on the main betting screen. Allow editing
    and extras, explain unmet restrictions, show leaked bets when required,
    and request confirmation before locking wagers through Game.submit_bets
    """
    if not identified:
        page(ui, 'Pass to Player {}'.format(player.id), 'Balance ${}'.format(player.balance),
             '1-4 select team', 'Next to begin')

    while not player.submitted:
        needed = game.amount_to_minimum(player.rfid)
        total = sum(player.bets)
        if needed:
            bet_line = 'Bet ${} / min ${}'.format(total, game.minimum_bet(player.rfid))
        else:
            bet_line = 'Bet ${} - ready'.format(total)

        ui.show('P{}  Balance ${}'.format(player.id, player.balance),
                bet_line, 'Choose a team (1-4)', 'Next:Done Back:Menu')
        key = ui.read_event(reader) if reader is not None else ui.read()
        if isinstance(key, tuple) and key[0] == 'card':
            play_sound(ui, 'card_tap')
            play_powerup(ui, game, player, card=key[1], reader=reader)
            continue

        if key in ('1', '2', '3', '4'):
            edit_bet(ui, game, player, int(key)-1)
        elif key == 'b':
            extras(ui, game, player, reader)
        elif key == 'n':
            teams_bet_on = 0
            for amount in player.bets:
                if amount > 0:
                    teams_bet_on += 1

            if game.amount_to_minimum(player.rfid):
                page(ui, 'Bet below minimum', 'Need ${} more'.format(game.amount_to_minimum(player.rfid)),
                     'Next to edit')
            elif player.one_team_only and teams_bet_on > 1:
                page(ui, 'ONE_TEAM active', 'Use only one team', 'B menu clears bets', 'Next to edit')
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


def register_players(ui, game, reader=None):
    """Collect player registrations until Next with 2+ players or a full roster

    With reader, accept unique player-card taps through Game.add_player
    Without it, key '1' adds a simulated PLAYER1, PLAYER2, etc. Keep existing
    registrations when revisiting the screen; six players finish immediately
    """
    message = ''

    while len(game.players) < 6:
        count = len(game.players)
        ui.show('Tap card to join' if reader else '1: Add player',
                '{} players joined'.format(count), message,
                'Next: Start game' if count >= 2 else 'Need 2 to start')
        event = ui.read_event(reader)

        if event == 'n':
            if count >= 2:
                return

            message = 'Need another player'
        elif isinstance(event, tuple) and event[0] == 'card':
            play_sound(ui, 'card_tap')
            player = game.add_player(event[1])
            if player:
                message = 'Player {} joined'.format(player.id)
            else:
                message = 'Power-up, not ID' if event[1] in game.cards else 'Already joined'
        elif event == '1' and reader is None:
            player = game.add_player('PLAYER{}'.format(count + 1))
            message = 'Player {} joined'.format(player.id)
        elif event == 'b':
            message = 'Tap cards to join' if reader else '1 adds a player'


def identify_player(ui, game, reader):
    """Wait for a living, unsubmitted player's card and return that Player

    reader is required. Reject unknown IDs, eliminated players, and repeat
    turns. Registered power-up taps open the power-up flow before resuming
    identification. Return None on Back so the caller can navigate away
    """
    while True:
        ui.show('Ready for next turn', 'Tap card, then lift', '',
                'Back: Add players' if game.can_reopen_registration() else 'Back: View hints')
        event = ui.read_event(reader)
        if event == 'b':
            return None

        if not isinstance(event, tuple) or event[0] != 'card':
            continue

        play_sound(ui, 'card_tap')
        if event[1] in game.cards:
            play_powerup(ui, game, card=event[1], reader=reader)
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


def setup_game(ui, game, reader):
    """Run registration and show the team list until Next accepts the roster

    Back from the team list reopens registration with all joined players
    retained. reader may be None for simulated player registration
    """
    while True:
        register_players(ui, game, reader)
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
            sound = 'market_reveal'

        key = page(ui, *screens[index], sound=sound)
        revealed = True
        if key == 'b':
            index = max(0, index - 1)
        else:
            index += 1


def run_game(ui, reader=None):
    """Play one complete game and return the finished Game object

    ui supplies screen/input methods; reader optionally enables physical
    registration and turns in card-tap order. Without it, use simulated IDs
    and registration-order turns. Handle setup, hints, betting, settlement,
    and results until at most one player survives, then show the winner
    Raise ValueError if config.BET_STEP is not a positive integer
    """
    # Play until there is one player left or everyone is out
    if type(config.BET_STEP) is not int or config.BET_STEP <= 0:
        raise ValueError('config.BET_STEP must be a positive whole number')

    game = Game()

    while game.phase != 'GAME_OVER':
        if game.phase == 'SETUP':
            setup_game(ui, game, reader)

        # Preserve the first scenario when navigating back to registration
        event = None
        if game.round == 0:
            event = game.event

        game.start_round(event)
        if not round_intro(ui, game):
            continue

        game.begin_betting()

        if reader is not None:
            while not game.all_bets_submitted():
                player = identify_player(ui, game, reader)

                if player is None:
                    if game.reopen_registration():
                        break

                    page(ui, *game.current_hint_lines())
                    continue

                take_turn(ui, game, player, identified=True, reader=reader)
        else:
            for player in game.active_players():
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
    """Start the configured PC/Pico interface and offer replay after each game

    Enable panel, RFID, and buzzer hardware only on MicroPython and when their
    config flags are set. Handle KeyboardInterrupt/EOFError during play with
    a stop message, and close any initialized buzzer when leaving the loop
    Hardware setup errors propagate to the caller
    """
    import sys

    on_pico = sys.implementation.name == 'micropython'
    if config.USE_PANEL and on_pico:
        ui = Panel()
    else:
        ui = Console()

    reader = None
    if config.USE_RFID and on_pico:
        from rfid import RC522

        reader = RC522()

    ui.card_reader = reader
    ui.buzzer = None

    try:
        if config.USE_BUZZER and on_pico:
            from buzzer import Buzzer

            ui.buzzer = Buzzer()

        while True:
            run_game(ui, reader)
            ui.show('Play again?', 'N:New game B:Exit')
            key = ui.read()
            while key not in ('n', 'b'):
                key = ui.read()

            if key == 'b':
                ui.show('Game finished')
                return
    except (KeyboardInterrupt, EOFError):
        ui.show('Game stopped')
    finally:
        if ui.buzzer is not None:
            ui.buzzer.close()


if __name__ == '__main__':
    main()
