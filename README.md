# Pico sports game

A MicroPython game for 2-6 players using fictional teams and pretend money
Each team plays a separate match, winning bets add money, and losing bets subtract money

## Files

| File | Purpose |
| --- | --- |
| `main.py` | Starts the game when the Pico boots |
| `interface.py` | LCD screens, buttons, and game flow |
| `game.py` | Players, rounds, card use, and balance settlement |
| `player.py` | One player's balance, bets, and effects |
| `events.py` | Hint scenarios and random match results |
| `powerups.py` | Player-specific power-up effects |
| `card_registry.py` | Registers and saves physical power-up card UIDs |
| `rfid.py` | RC522 reader and card-tap detection |
| `encoder.py` | Rotary knob movement |
| `buzzer.py` | Card beep and result melody |
| `config.py` | Game settings and GPIO assignments |

All eleven Python files belong in the Pico's root directory
The game uses the LCD, six buttons, RFID reader, rotary encoder, and passive buzzer
All hardware is required and uses the fixed wiring below

## Wiring

Use GP numbers, not physical header pin numbers

| Component | Connections |
| --- | --- |
| 20x4 I2C LCD | SDA GP28, SCL GP27, address `0x27` |
| Team buttons 1-4 | GP18, GP19, GP20, GP21 |
| Next / Back buttons | GP22 / GP26 |
| RC522 reader | SDA/SS GP2, SCK GP3, MOSI GP4, MISO GP5, RST GP6 |
| Rotary encoder | CLK GP11, DT GP16, SW GP17 |
| Passive buzzer | Signal GP12 |

Buttons connect their GPIO to GND and use internal pull-ups
Connect the RC522 to 3V3 and GND, leaving IRQ disconnected
The encoder uses GND and, if its module requires power, 3V3
The LCD driver expects a PCF8574 backpack with RS=P0, E=P2, backlight=P3, and D4-D7=P4-P7
The LCD uses SoftI2C and the RFID reader uses SoftSPI with the configured pins

## Upload

Use a Pico with MicroPython installed
The computer is only needed to upload files and access the board's serial REPL

To set up the upload tool from this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

In VS Code, press **Ctrl+Shift+B** to upload the Python files and restart the Pico
Choose `auto` for a single connected board, or enter its COM port
Close any other serial connection before uploading

The tasks **Pico: Open serial REPL** and **Pico: List connected devices** are also available
In the REPL, Ctrl+C stops the game, Ctrl+D restarts it, and Ctrl+] exits the connection

Uploads replace the runtime Python files but leave `powerup_cards.json` intact
Keep that registry on the same board, or back it up before moving to another Pico:

```powershell
.\.venv\Scripts\python.exe -m mpremote connect auto fs cp :powerup_cards.json powerup_cards.json
```

## Register power-up cards

Use separate cards for player IDs and the printed power-up deck
Stop the game with Ctrl+C in the Pico REPL, then run:

```python
import card_registry
card_registry.main()
```

Follow the serial prompts and fully lift each card after tapping
The scanner registers 15 cards in this order:

| Card | Copies | Effect for the current round |
| --- | --- | --- |
| Double Down | 2 | Doubles the player's net gain or loss |
| Loss Insurance | 2 | Halves a net loss, rounding the loss down |
| Inside Information | 2 | Privately shows a team tied for the worst actual outcome |
| Raise the Stakes | 2 | Doubles the required minimum, capped at the player's balance |
| Buyout | 2 | Gives the scanned owner 25% of the target's positive net profit |
| Betting Leak | 3 | Makes the player show their bets before submitting |
| Odds Manipulation | 2 | Adds 10% profit to winning bets on one chosen team for everyone |

Each accepted UID is saved immediately to `powerup_cards.json`
Duplicates are rejected and an interrupted registration resumes at the next missing card
Restart the game with Ctrl+D when registration is complete
Nothing is written to the cards themselves

To correct a mislabelled card, remove its UID and run registration again:

```python
cards = card_registry.load_cards()
del cards['REPLACE_WITH_WRONG_UID']
card_registry.save_cards(cards)
card_registry.main()
```

## Play

1. Tap and lift each player's ID card to join
2. Press Next after 2-5 players, or register six to finish automatically
3. Read the team list, round minimum, and hints
4. Tap a player ID to start that player's turn
5. Press a team button to edit its bet, turn the knob to adjust, and press the knob or Next to save
6. Press Next from the betting screen and confirm to submit
7. After everyone submits, view match results and player balances

The knob controls the bet amount in the editor, while team buttons select teams on the betting screen
Back cancels the edit, and Back from the main betting screen shows the current bets
Tap power-up cards directly on the main betting screen; there is no options menu
To clear a bet, select its team and turn the amount down to zero

Players may take turns in any card-tap order
Unknown IDs, eliminated players, and players who already submitted cannot take a turn
The total minimum wager increases each round, capped at each player's remaining balance
Play continues until at most one player has money left
A new game clears player registrations and refreshes power-up card uses

Back can reopen registration during round one until the first player starts their turn
The existing roster and hint scenario are preserved
Results pages support Back to revisit earlier pages

## Play a power-up

Tap the card on the affected player's main betting screen
Alternatively, tap it between turns and then scan the affected player's ID
The player receiving the effect must still be alive and must not have submitted

Buyout asks for a different living player's ID as the recipient, who may already have submitted
Odds Manipulation asks for a team using buttons 1-4
Next confirms the effect and Back cancels without using the card
Inside Information shows the first team tied for the worst drawn outcome and notes ties

The physical deck handles which power-up cards have been used
Double Down, Loss Insurance, Betting Leak, and Raise the Stakes do not stack on one player
Different effects can combine, and both Odds Manipulation cards can boost the same team

Settlement applies team bonuses, nets wins and losses, applies Double Down and insurance, then transfers Buyouts
Buyouts use the target's profit before transfers, so receiving a Buyout does not create profit for another Buyout to claim
Fractional bonus and Buyout dollars round down, and balances cannot go below zero
Effects reset each round; the game does not track used card UIDs

## Settings and checks

Change starting balance, round minimums, teams, and bet step in `config.py`
Keep four teams and update the hints in `events.py` if their names change
Each hint has four lines of at most 20 characters
Each scenario has four win percentages in team order and is used once before the deck refills

The encoder uses two transitions per step with the fixed direction for this wiring
Sound effects briefly pause input while they play

To check the reader on the Pico, stop the game and run:

```python
import rfid
rfid.main()
```

The test prints the reader version and each UID after a tap and removal
Use one card at a time and confirm each player card has a stable, distinct UID
The reader supports 4-, 7-, and 10-byte ISO 14443A UIDs
