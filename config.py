# Game config settings. Used in events.py, player.py, and main.py
STARTING_BALANCE = 1000 # Each player starts with this amound of money
STARTING_MINIMUM = 100 # First round minimum bet
MINIMUM_INCREASE = 100 # Minimum bet increases by this amount each round
BET_STEP = 10 # Increment/decrement bets by this amount when using encoder

# Team names correlating to 4 team select buttons. Order must match events.py hints and chances order
TEAM_NAMES = ["Tigers", "Dolphins", "Eagles", "Lions"]


## Hardware: GP numbers, not physical header pin numbers
## Central registry of all pin numbers for easy changes

# 20x4 I2C LCD
LCD_SDA_GPIO = 28
LCD_SCL_GPIO = 27
LCD_ADDRESS = 0x27

# Six buttons: four teams in TEAM_NAMES order, then Next and Back
TEAM_GPIOS = (18, 19, 20, 21)
NEXT_GPIO = 22
BACK_GPIO = 26

# RFID-RC522 reader
RFID_SCK_GPIO = 3
RFID_MOSI_GPIO = 4
RFID_MISO_GPIO = 5
RFID_CS_GPIO = 2
RFID_RST_GPIO = 6

# Rotary encoder with push switch: CLK, DT, SW
ENCODER_CLK_GPIO = 11
ENCODER_DT_GPIO = 16
ENCODER_SW_GPIO = 17

# Buzzer signal
BUZZER_GPIO = 12
