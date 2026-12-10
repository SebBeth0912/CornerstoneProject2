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
- `card_registry.py`: guided registration and persistent power-up card IDs.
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

With the Pico running MicroPython, **Ctrl+Shift+B** uploads the runtime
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

### Register the 15 printed power-up cards

The easiest method is the guided scanner on the Pico. No UID typing or card
memory programming is needed. Keep player ID cards separate from this deck.

1. Upload with **Ctrl+Shift+B**, then open **Pico: Open serial REPL** and press
   **Ctrl+C** to stop the game.
2. Run these two lines:

   ```python
   import card_registry
   card_registry.main()
   ```

3. Tap and fully lift each card when requested, in this order: **2 Double Down,
   2 Loss Insurance, 2 Inside Information, 2 Raise the Stakes, 2 Buyout,
   3 Betting Leak, 2 Odds Manipulation**. The USB console prints the requested
   type and each saved UID. Keep only one card near the reader.
4. After the completion message, press **Ctrl+D** to restart the game.

Each tap is saved immediately to `powerup_cards.json` on the Pico. Duplicate
UIDs are rejected. If interrupted, run the scanner again to continue at the
next missing card. With `USE_BUZZER = True`, each read beeps after you lift
the card, including duplicate cards. If you already registered the original
14 cards, rerun the scanner after uploading: it asks only for the extra
Raise the Stakes card. The normal upload task deliberately does not overwrite
this file, so subsequent code uploads preserve registration. To back it up,
close the serial REPL and run from this folder:

```powershell
.\.venv\Scripts\python.exe -m mpremote connect auto fs cp :powerup_cards.json powerup_cards.json
```

The JSON maps UID strings to the uppercase card types below. To correct a
mislabelled card, stop the game, remove just that UID from the registry, save,
then rerun the scanner. For example, in the Pico REPL:

```python
cards = card_registry.load_cards()
del cards['REPLACE_WITH_THE_WRONG_UID']
card_registry.save_cards(cards)
card_registry.main()
```

### Play a power-up

During a player's main betting screen, tap the power-up; it affects that
current player. For attacks, play it during the target's turn. **Buyout then
asks the card owner to tap their own player ID**, followed by confirmation.
The owner must be another living player; they may already have submitted.
For Odds Manipulation, choose the team with buttons 1-4 and confirm.

You can also tap a power-up at the between-turn ID prompt: first tap the
affected player's ID when asked, then follow the same prompts. Back cancels
without using the card. All targeted effects must be played before that
player submits. In the bet editor or other pages, return to the main betting
screen before scanning. **Back > 2:Power-up** opens an explicit scan prompt;
PC play uses a selectable card menu there for simulation.

| Card type | Copies | Effect for this round |
| --- | --- | --- |
| `DOUBLE_DOWN` | 2 | Doubles the player's net gain or loss. Balance cannot fall below zero. |
| `LOSS_INSURANCE` | 2 | Halves the player's net loss; gains are unchanged. |
| `INSIDE_INFORMATION` | 2 | Privately displays one team with the worst actual outcome. Losing teams tie; if all win, all teams tie. |
| `RAISE_THE_STAKES` | 2 | Requires twice the round minimum, capped at the target's entire balance. |
| `BUYOUT` | 2 | Transfers 25% of the target's positive net round profit to the scanned owner. No profit means no transfer. |
| `BETTING_LEAK` | 3 | Requires the player to show everyone their bets on screen before confirming submission. |
| `ODDS_MANIPULATION` | 2 | Adds 10% to the profit from winning bets on the selected team for every player, including submitted players. Losing bets and win chances are unchanged. |

For example, a winning $100 bet pays $110 profit with one Odds Manipulation,
or $120 with both cards on that team. Different teams can each receive a
bonus. Bonuses apply before netting wins/losses, Double Down, Loss Insurance,
and finally Buyout. Buyout transfers settle simultaneously and do not create
additional winnings that another Buyout can tax. Two Buyouts on one target
each receive 25% of the same profit, for 50% total. Fractional bonus dollars,
Buyout dollars and insured losses round down to whole dollars.

Each physical UID is usable **once per game** after a successful confirmation.
Cancelled or rejected plays do not use it. Different effects may combine;
Double Down, insurance, leak and raised minimum do not stack on one player.
Effects reset each round; starting a new game refreshes all card uses.
Ownership is enforced by the physical cards, not a software hand inventory.
Registered power-ups cannot be used as player IDs. Hidden results are drawn
once when the round starts, allowing Inside Information to reveal a real
outcome; public results remain hidden until everyone submits.

## Git

This repository has no initial commit yet. After reviewing the files:

```powershell
git add .
git diff --cached --stat
git commit -m "Prepare playable game and clean project layout"
```

Only source, tests, documentation, and editor tasks belong in the commit.
