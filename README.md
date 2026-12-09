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

Join with 2-6 players and pass the controls between them. On PC, press `1`
once per player, then `n` to finish registration (six players finish automatically).
Use `1`-`4` to choose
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
- `rfid.py`: RC522 UID reader and standalone card test.
- `encoder.py`: rotary input with quadrature decoding and bounce cancellation.
- `buzzer.py`: card-tap beep and market-reveal melody using PWM.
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

`USE_PANEL = True` in `config.py` enables the LCD/buttons on the Pico; PC play
still uses the console. Set it to `False` for Pico USB serial console play.
Team buttons use GP18/19/20/21, Next uses GP22, and Back uses GP26.
The LCD uses SDA=GP28 and SCL=GP27 with `LCD_I2C_BUS = None` (software I2C).
Use GP numbers, not header pin numbers. The user has verified the LCD,
buttons and RFID by playing two rounds on the board.

The panel expects a 20x4 HD44780 LCD with PCF8574 backpack mapping RS=P0,
E=P2, backlight=P3, D4-D7=P4-P7. Buttons use internal pull-ups and connect
to GND. The RGB driver is not implemented.

### Buzzer sounds

`USE_BUZZER = True` enables a passive buzzer on `BUZZER_GPIO` (GP12).
Card taps on registration and player-identification screens give a 60 ms
beep, including unregistered or duplicate cards. Holding a card does not
repeat the beep. Market results play three short rising notes and one long
final note once per reveal; navigating back does not replay the melody.
The screen displays the results before the melody starts.

Effects briefly pause input processing (60 ms for taps, 685 ms for reveals).
Set `USE_BUZZER = False` to mute. PC console play stays silent. An active
fixed-pitch buzzer will not reproduce the melody's pitches. Upload `buzzer.py`
with the other runtime files; the VS Code upload task includes it.

### Rotary bet control

`USE_ENCODER = True` enables the knob in panel mode. Current wiring:
CLK=GP11, DT=GP16, SW=GP17. Use GND for the common/negative connection;
if the encoder module has a positive supply pin, use 3.3V.

Press a team button to edit that team's bet. Turn the knob to adjust by
`BET_STEP` ($10), then press the knob or Next to save. Back cancels the edit.
The amount stays between zero and the balance available after other bets.
The existing button shortcuts also work: 1 adds, 2 subtracts, 3 sets the
maximum and 4 clears. Outside the editor, turning does nothing and pressing
the knob acts as Next. Submitting a turn still requires confirmation.

Set `ENCODER_REVERSE = True` if clockwise decreases the amount. The default
`ENCODER_EDGES_PER_STEP = 4` suits a full-cycle detent; try 2 if it takes two
physical clicks to change the amount. Set `USE_ENCODER = False` to return to
button-only editing. Encoder hardware still needs testing on the Pico.

The LCD shows player/balance, total bet/minimum, and two short navigation
lines. The editor shows only the team, amount/available maximum, and knob
instructions. Unchanged LCD rows are not redrawn, reducing update traffic.
The driver uses [MicroPython pin interrupts](https://docs.micropython.org/en/v1.26.0/library/machine.Pin.html#machine.Pin.irq)
to capture rotation while the LCD updates.

### RFID player cards

`USE_RFID = True` enables the RC522 on MicroPython. PC play keeps simulated
player IDs; set `USE_RFID = False` to play on a Pico without a reader.
Tap and lift each unique card to join; there is no player-count menu or
confirmation after each card. Next starts with 2-5 players; the sixth unique
card automatically finishes registration. Duplicate taps do not add players.
Each player starts with `STARTING_BALANCE` ($1000
by default). After the round hints, players can tap in any order to begin
their turns. Unknown cards, eliminated players, and repeat turns are rejected.
Balances carry across rounds; restarting or choosing a new game clears all
registrations and balances. Nothing is written to the cards.

Back from the team list returns to registration. Back from the first-round
intro or the initial turn card prompt also reopens registration, keeping all
joined players and the same scenario. This is available until someone saves
a bet or submits a turn; after that the roster stays fixed. Back from hints
returns to the round intro, and Back from later turn card prompts reviews the
hints. Back also dismisses notices/review pages. Results have separate balance
pages for players 1-3 and 4-6, with Back to revisit the previous page.

The configured wiring uses **GP numbers**, with software SPI
(`RFID_SPI_BUS = None`): SDA/SS=GP2, SCK=GP3, MOSI=GP4, MISO=GP5, RST=GP6.
Connect reader VCC to Pico **3V3(OUT)** and GND to GND; IRQ is unused.
These signal assignments are not a hardware SPI pin combination, so leave
the bus as `None` unless you rewire to a valid hardware SPI combination.

First upload the project, open the serial REPL, and stop the running game
with Ctrl+C. Run:

```python
import rfid
rfid.main()
```

The test prints the reader version, then prints a UID after each tap and
removal. Test each Husky Card several times to confirm its UID stays the
same, and confirm the two cards have different UIDs. Ctrl+C stops the test;
Ctrl+D restarts the game. If no UID appears, try the tag supplied with the
RC522 to distinguish a card compatibility problem from a wiring problem.
Keep just one card near the reader, outside a wallet with other cards.

The RC522 supports ISO/IEC 14443A cards; the user's Northeastern Husky Card
has been read successfully. This driver handles 4-, 7-, and 10-byte UIDs, but cards with
changing/random UIDs cannot serve as stable player identifiers. It only reads
the radio UID, not a student number or account balance. See the [NXP reader specification](https://www.nxp.com/docs/en/data-sheet/MFRC522.pdf)
and [MicroPython Pico SPI reference](https://docs.micropython.org/en/latest/rp2/quickref.html#hardware-spi-bus).

To recreate the optional upload environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

With the Pico running MicroPython, **Ctrl+Shift+B** uploads the nine runtime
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
