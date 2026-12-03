"""Playable console and Pico panel interface."""
import config
from game import Game

# All hardware pins and bus settings are in config.py.



class Console:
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
        from machine import I2C, Pin
        from time import sleep_ms
        pins = (config.LCD_SDA_GPIO, config.LCD_SCL_GPIO)
        if buttons:
            if len(config.TEAM_GPIOS) != 4:
                raise ValueError('Set four team button GP numbers')
            pins += tuple(config.TEAM_GPIOS) + (config.NEXT_GPIO, config.BACK_GPIO)
        if any(type(p) is not int or not 0 <= p <= 28 for p in pins):
            raise ValueError('Set LCD and all six button GP numbers in config.py')
        if len(set(pins)) != len(pins):
            raise ValueError('Each LCD/button GPIO must be different')
        self.sleep = sleep_ms
        self.i2c = I2C(config.LCD_I2C_BUS, sda=Pin(config.LCD_SDA_GPIO), scl=Pin(config.LCD_SCL_GPIO), freq=100000)
        if config.LCD_ADDRESS not in self.i2c.scan():
            raise ValueError('LCD not found; check address and wiring')
        self.buttons = [Pin(p, Pin.IN, Pin.PULL_UP) for p in pins[2:]]
        # HD44780 / PCF8574: RS=P0, E=P2, backlight=P3, D4-D7=P4-P7.
        sleep_ms(50)
        for nibble in (0x30, 0x30, 0x30, 0x20):
            self.pulse(nibble)
            sleep_ms(5)
        for command in (0x28, 0x08, 0x01, 0x06, 0x0C):
            self.write(command)
            sleep_ms(2)

    def pulse(self, nibble):
        value = nibble | 0x08
        self.i2c.writeto(config.LCD_ADDRESS, bytes((value, value | 0x04, value)))

    def write(self, value, data=0):
        self.pulse((value & 0xF0) | data)
        self.pulse(((value << 4) & 0xF0) | data)

    def show(self, *lines):
        for row, position in enumerate((0x00, 0x40, 0x14, 0x54)):
            self.write(0x80 | position)
            line = lines[row] if row < len(lines) else ''
            for character in (line + ' ' * 20)[:20]:
                self.write(ord(character), 1)

    def read(self):
        keys = ('1', '2', '3', '4', 'n', 'b')
        while True:
            pressed = [i for i, button in enumerate(self.buttons) if button.value() == 0]
            if len(pressed) == 1:
                self.sleep(25)
                index = pressed[0]
                if self.buttons[index].value() == 0:
                    # Require a stable release so holding a button cannot repeat.
                    while True:
                        while any(button.value() == 0 for button in self.buttons):
                            self.sleep(5)
                        self.sleep(25)
                        if all(button.value() == 1 for button in self.buttons):
                            return keys[index]
            self.sleep(5)


def page(ui, *lines):
    ui.show(*lines)
    while ui.read() != 'n':
        pass


def edit_bet(ui, game, player, team):
    amount = player.bets[team]
    maximum = player.balance - sum(player.bets) + amount
    while True:
        ui.show('P{} {}'.format(player.id, config.TEAM_NAMES[team]),
                'Bet ${} / ${}'.format(amount, maximum),
                '1:+{} 2:-{}'.format(config.BET_STEP, config.BET_STEP),
                '3:Max 4:0 N:OK B:Undo')
        key = ui.read()
        if key == '1':
            amount = min(maximum, amount + config.BET_STEP)
        elif key == '2':
            amount = max(0, amount - config.BET_STEP)
        elif key == '3':
            amount = maximum
        elif key == '4':
            amount = 0
        elif key == 'n':
            if not game.set_bet(player.rfid, team, amount):
                raise RuntimeError('Could not save bet')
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
            page(ui, *['{} ${}'.format(config.TEAM_NAMES[i], amount)
                       for i, amount in enumerate(player.bets)])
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


def take_turn(ui, game, player):
    page(ui, 'Pass to Player {}'.format(player.id), 'Balance ${}'.format(player.balance),
         '1-4 select team', 'Next to begin')
    while not player.submitted:
        ui.show('P{} ${} Min${}'.format(player.id, player.balance, game.minimum_bet(player.rfid)),
                'Bet${} Need${}'.format(sum(player.bets), game.amount_to_minimum(player.rfid)),
                '1-4:Team N:Submit', 'B:Review/cards/clear')
        key = ui.read()
        if key in ('1', '2', '3', '4'):
            edit_bet(ui, game, player, int(key)-1)
        elif key == 'b':
            extras(ui, game, player)
        elif key == 'n':
            if game.amount_to_minimum(player.rfid):
                page(ui, 'Bet below minimum', 'Need ${} more'.format(game.amount_to_minimum(player.rfid)),
                     'Next to edit')
            elif player.one_team_only and sum(amount > 0 for amount in player.bets) > 1:
                page(ui, 'ONE_TEAM active', 'Use only one team', 'B menu clears bets', 'Next to edit')
            else:
                ui.show('Lock ${}?'.format(sum(player.bets)), 'Cannot edit after', 'N:Lock B:Keep editing')
                if ui.read() == 'n' and not game.submit_bets(player.rfid):
                    raise RuntimeError('Could not submit bets')


def run_game(ui):
    """Play one full game; return it for inspection in tests or Thonny."""
    if type(config.BET_STEP) is not int or config.BET_STEP <= 0:
        raise ValueError('config.BET_STEP must be a positive whole number')
    ui.show('Sports betting game', '1:2 players 2:3', '3:4 players', 'Choose player count')
    key = ui.read()
    while key not in ('1', '2', '3'):
        key = ui.read()
    game = Game()
    for number in range(int(key) + 1):
        game.add_player('PLAYER{}'.format(number + 1))
    page(ui, *['{}: {}'.format(i+1, name) for i, name in enumerate(config.TEAM_NAMES)])
    while game.phase != 'GAME_OVER':
        if not game.start_round():
            raise RuntimeError('Could not start round')
        page(ui, 'Round {}'.format(game.round), 'Minimum ${}'.format(game.round_minimum()),
             'Next: hints', 'Next advances pages')
        page(ui, *game.current_hint_lines())
        game.begin_betting()
        for player in game.active_players():
            take_turn(ui, game, player)
        if not game.resolve_round():
            raise RuntimeError('Could not resolve round')
        page(ui, *['{} {}'.format(config.TEAM_NAMES[i], 'WON' if won else 'LOST')
                   for i, won in enumerate(game.match_results())])
        page(ui, *['P{}: ${}{}'.format(p.id, p.balance, ' OUT' if not p.alive else '')
                   for p in game.players])
    winner = game.get_winner()
    page(ui, 'Player {} wins!'.format(winner.id) if winner else 'Everyone is out!',
         'Game over', 'Next to continue')
    return game



def main():
    ui = Panel() if config.USE_PANEL else Console()
    try:
        while True:
            run_game(ui)
            ui.show('Play again?', 'N:New game B:Exit')
            key = ui.read()
            while key not in ('n', 'b'):
                key = ui.read()
            if key == 'b':
                ui.show('Game finished')
                return
    except (KeyboardInterrupt, EOFError):
        ui.show('Game stopped')


if __name__ == '__main__':
    main()
