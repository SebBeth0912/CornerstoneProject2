# Screens and controls for the computer and Pico
import config
from game import Game

# All hardware pins and bus settings are in config.py



class Console:
    def read_event(self, reader=None):
        if reader is None:
            return self.read()
        import select
        import sys
        import time
        poll = select.poll()
        poll.register(sys.stdin, select.POLLIN)
        print('Tap a card, n=Next, b=Back, q=Quit')
        while True:
            if poll.poll(0):
                key = sys.stdin.read(1).lower()
                if key == 'q':
                    raise KeyboardInterrupt
                if key in ('n', 'b'):
                    return key
            uid = reader.poll_card()
            if uid is not None:
                return ('card', uid)
            time.sleep(0.01)

    def show(self, *lines):
        print('\n' + '\n'.join(lines))

    def read(self):
        while True:
            key = input('[1-4, n=Next, b=Back, q=Quit] ').strip().lower()
            if key == 'q':
                raise KeyboardInterrupt
            if key in ('1', '2', '3', '4', 'n', 'b'):
                return key


class Panel:
    def __init__(self, buttons=True):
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
        value = nibble | 0x08
        self.i2c.writeto(config.LCD_ADDRESS, bytes((value, value | 0x04, value)))

    def write(self, value, data=0):
        self.pulse((value & 0xF0) | data)
        self.pulse(((value << 4) & 0xF0) | data)

    def show(self, *lines):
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
        if self.encoder:
            self.encoder.clear()

    def read_bet(self):
        return self.read(rotation=True)

    def read_event(self, reader=None):
        return self.read(reader=reader)

    def read(self, rotation=False, reader=None):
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
    buzzer = getattr(ui, 'buzzer', None)
    if buzzer is not None:
        getattr(buzzer, effect)()


def page(ui, *lines, sound=None):
    ui.show(*lines)
    if sound is not None:
        play_sound(ui, sound)
    while True:
        key = ui.read()
        if key in ('n', 'b'):
            return key


def edit_bet(ui, game, player, team):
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


def extras(ui, game, player):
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
            ui.show('Apply to current P{}'.format(player.id), '1:All-in 2:Double min',
                    '3:One team 4:Clear', 'N/B:Cancel')
            choice = ui.read()
            if choice in ('1', '2', '3', '4'):
                card = ('ALL_IN', 'DOUBLE_MINIMUM', 'ONE_TEAM', 'CLEAR_EFFECTS')[int(choice)-1]
                success = game.use_powerup(player.rfid, card)
                page(ui, card, 'Applied' if success else 'Card unavailable',
                     'Minimum ${}'.format(game.minimum_bet(player.rfid)), 'Next to return')


def take_turn(ui, game, player, identified=False):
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
        key = ui.read()
        if key in ('1', '2', '3', '4'):
            edit_bet(ui, game, player, int(key)-1)
        elif key == 'b':
            extras(ui, game, player)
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
                ui.show('Place ${} in bets?'.format(sum(player.bets)), '',
                        'Next: Confirm', 'Back: Keep editing')
                if ui.read() == 'n':
                    game.submit_bets(player.rfid)


def register_players(ui, game, reader=None):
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
                message = 'Already joined'
        elif event == '1' and reader is None:
            player = game.add_player('PLAYER{}'.format(count + 1))
            message = 'Player {} joined'.format(player.id)
        elif event == 'b':
            message = 'Tap cards to join' if reader else '1 adds a player'


def identify_player(ui, game, reader):
    while True:
        ui.show('Ready for next turn', 'Tap card, then lift', '',
                'Back: Add players' if game.can_reopen_registration() else 'Back: View hints')
        event = ui.read_event(reader)
        if event == 'b':
            return None
        if not isinstance(event, tuple) or event[0] != 'card':
            continue
        play_sound(ui, 'card_tap')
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
    while True:
        register_players(ui, game, reader)
        if page(ui, *['{}: {}'.format(i+1, name)
                      for i, name in enumerate(config.TEAM_NAMES)]) == 'n':
            return


def round_intro(ui, game):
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
                take_turn(ui, game, player, identified=True)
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
