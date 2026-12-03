# Edit these settings, then restart the program.
STARTING_BALANCE = 1000
STARTING_MINIMUM = 100
MINIMUM_INCREASE = 100

# The four buttons select these teams. Each plays a separate match.
TEAM_NAMES = ["Tigers", "Sharks", "Eagles", "Bulls"]

# Use positive whole numbers for balances and minimum bets.
# Keep exactly four teams, in the same order as the results in events.py.

# Hardware: use GP numbers, not physical header pin numbers.
# None means not assigned yet. Power and GND connections are not GPIO settings.

# 20x4 I2C LCD (the currently connected screen).
LCD_I2C_BUS = 0
LCD_SDA_GPIO = 27
LCD_SCL_GPIO = 26
LCD_ADDRESS = 0x27

# Six buttons: four teams in TEAM_NAMES order, then Next and Back.
# Connect each button between its GPIO and GND; internal pull-ups are used.
TEAM_GPIOS = (None, None, None, None)
NEXT_GPIO = None
BACK_GPIO = None

# RFID-RC522 reader, SPI connection. On this module SDA is the CS/SS pin.
RFID_SPI_BUS = None
RFID_SCK_GPIO = 3
RFID_MOSI_GPIO = 4
RFID_MISO_GPIO = 5
RFID_CS_GPIO = 2
RFID_RST_GPIO = 6
RFID_IRQ_GPIO = None  # Optional; leave None if unused.

# Rotary encoder with push switch: CLK, DT, SW.
ENCODER_CLK_GPIO = 16
ENCODER_DT_GPIO = 17
ENCODER_SW_GPIO = 18

# Buzzer signal and RGB LED channels.
BUZZER_GPIO = 12
RGB_RED_GPIO = 15
RGB_GREEN_GPIO = 14
RGB_BLUE_GPIO = 13

# Console works on a PC or Pico USB serial connection.
# Enable the panel only after assigning all six button pins above.
USE_PANEL = False
BET_STEP = 10

# RFID, encoder, buzzer and RGB assignments are reserved; no drivers yet.
