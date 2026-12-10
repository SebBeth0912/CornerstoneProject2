# Sounds for the buzzer
import config


class Buzzer:
    """Play blocking sound effects through the Pico's passive PWM buzzer"""

    def __init__(self):
        """Initialize a silent PWM output using config.BUZZER_GPIO

        Requires MicroPython's machine module. Raise ValueError if the pin
        is invalid or overlaps another enabled device's configured pins
        """
        from machine import Pin, PWM
        from time import sleep_ms

        pin = config.BUZZER_GPIO
        if type(pin) is not int or not 0 <= pin <= 28:
            raise ValueError('Set a valid BUZZER_GPIO in config.py')

        used_pins = []

        if config.USE_PANEL:
            used_pins.extend((
                config.LCD_SDA_GPIO,
                config.LCD_SCL_GPIO,
                config.NEXT_GPIO,
                config.BACK_GPIO
            ))
            used_pins.extend(config.TEAM_GPIOS)
            if config.USE_ENCODER:
                used_pins.extend((
                    config.ENCODER_CLK_GPIO,
                    config.ENCODER_DT_GPIO,
                    config.ENCODER_SW_GPIO
                ))

        if config.USE_RFID:
            used_pins.extend((
                config.RFID_SCK_GPIO,
                config.RFID_MOSI_GPIO,
                config.RFID_MISO_GPIO,
                config.RFID_CS_GPIO,
                config.RFID_RST_GPIO,
                config.RFID_IRQ_GPIO
            ))

        if pin in used_pins:
            raise ValueError('Buzzer GPIO overlaps another enabled device')

        self.sleep = sleep_ms
        self.pwm = PWM(Pin(pin), duty_u16=0)

    def _play(self, notes):
        """Play (frequency_hz, duration_ms) pairs, blocking until finished

        A zero frequency produces silence. Always silence the output on
        exit, including when playback raises an exception or is interrupted
        """
        # A frequency of 0 means a pause between notes
        try:
            for frequency, duration in notes:
                if frequency != 0:
                    self.pwm.freq(frequency)
                    self.pwm.duty_u16(32768)
                else:
                    self.pwm.duty_u16(0)

                self.sleep(duration)
        finally:
            # Turn the sound off even if the program is stopped with Ctrl+C
            self.pwm.duty_u16(0)

    def card_tap(self):
        """Play one 1800 Hz card acknowledgement beep, blocking for 60 ms"""
        self._play(((1800, 60),))

    def market_reveal(self):
        """Play the rising results melody, blocking for 685 ms including gaps"""
        # Three short rising notes, then a longer final "bahh"
        self._play((
            (392, 90), (0, 45),
            (440, 90), (0, 45),
            (494, 90), (0, 45),
            (659, 280)
        ))

    def close(self):
        """Silence the buzzer and release its PWM hardware resource"""
        self.pwm.duty_u16(0)
        self.pwm.deinit()
