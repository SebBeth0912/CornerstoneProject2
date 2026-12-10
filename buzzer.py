# Sounds for the buzzer
import config


class Buzzer:
    """Play blocking sound effects through the Pico's passive PWM buzzer"""

    def __init__(self):
        """Initialize a silent PWM output using config.BUZZER_GPIO

        Use the fixed buzzer GPIO and MicroPython's machine module
        """
        from machine import Pin, PWM
        from time import sleep_ms

        self.sleep = sleep_ms
        self.pwm = PWM(Pin(config.BUZZER_GPIO), duty_u16=0)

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
