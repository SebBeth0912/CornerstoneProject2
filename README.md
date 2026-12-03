# Sports betting classroom game

A playable game with fictional teams and pretend money. Each team plays a
separate match. Winning wagers add their value; losing wagers subtract it.
Unbet money stays in the player's balance.

## Play today

From this folder:

```powershell
.\.venv\Scripts\python.exe main.py
```

Or use `python main.py` with an installed Python interpreter. The game itself
has no third-party dependencies. In VS Code, use **Terminal > Run Task > Game: Play**.

Choose 2-4 players and pass the controls between them. Use `1`-`4` to choose
a team, `n` for Next, `b` for Back, and `q` to quit. In the bet editor, `1`
adds $10, `2` subtracts $10, `3` bets the available maximum, and `4` clears
the amount. Next saves; Back cancels. From the betting screen, Next submits
and asks for confirmation. Back opens review, power-ups, and clear-bet options.

The total minimum wager increases each round. Players below the minimum must
bet their remaining balance. Hints precede betting; random results are shared
by all players. Play continues until one or no players remain.

## Project layout

- `main.py`: entry point for PC or Pico.
- `interface.py`: playable console and LCD/button interface.
- `config.py`: game settings, input mode, and hardware assignments.
- `game.py`, `player.py`, `events.py`, `powerups.py`: game rules.
- `tests/`: game, power-up, and complete interface-flow checks.
- `docs/hardware-notes.txt`: original component and enclosure notes.
- `.vscode/`: play, test, and Pico upload tasks.
- `requirements-dev.txt`: optional Pico upload tool.

The presentation playback and preset demo rounds have been removed. Keep the
runtime Python files together for straightforward MicroPython uploads.
Generated caches, logs, and `.venv/` are ignored by Git; the environment and
bytecode caches are hidden from VS Code's file explorer.

## Verify changes

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Or run **Game: Run tests** in VS Code.

## Pico

The default `USE_PANEL = False` in `config.py` uses the USB serial console.
For the physical LCD/buttons, assign the four `TEAM_GPIOS`, `NEXT_GPIO`, and
`BACK_GPIO`, verify the LCD bus/pins against the actual wiring, then set
`USE_PANEL = True`. Use GP numbers, not header pin numbers. Existing pin
assignments are preserved and have not been verified on a connected board.

The panel expects a 20x4 HD44780 LCD with PCF8574 backpack mapping RS=P0,
E=P2, backlight=P3, D4-D7=P4-P7. Buttons use internal pull-ups and connect
to GND. Player registration is manual through the player-count menu.
RFID, rotary encoder, buzzer, and RGB drivers are not implemented.

To recreate the optional upload environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

With the Pico running MicroPython, **Ctrl+Shift+B** uploads the seven runtime
files and restarts it. Select `auto` for a single device or its COM port.
This overwrites matching runtime files on the board. **Pico: Open serial REPL**
opens the console; Ctrl+D restarts the game and Ctrl+] exits the console.
Close other serial connections before uploading. Old demo files already on
a board are not removed by the upload task, but `main.py` no longer uses them.

## Settings and power-ups

Edit starting balance, minimum increments, teams, and bet step in `config.py`.
Each scenario in `events.py` has four hint lines (20 characters maximum each)
and four win percentages in team order. The event deck uses every scenario
before refilling. Rename teams in the hints when changing their names.

Power-ups affect the current player before submission:

- `ALL_IN`: wager the whole balance.
- `DOUBLE_MINIMUM`: double the minimum, capped at the balance; does not stack.
- `ONE_TEAM`: submit wagers on only one team.
- `CLEAR_EFFECTS`: remove restrictions; usable once per player per round.

Attacks do not consume the recipient's self-card allowance. Effects reset each
round. Physical cards determine ownership; there is no software inventory.

## Git

This repository has no initial commit yet. After reviewing the files:

```powershell
git add .
git diff --cached --stat
git commit -m "Prepare playable game and clean project layout"
```

Only source, tests, documentation, and editor tasks belong in the commit.
