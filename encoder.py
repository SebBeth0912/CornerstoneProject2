# Read turns of the rotary knob


class Decoder:
    """Convert two-pin quadrature transitions into accumulated signed steps"""
    # Each pair of old/new pin readings gives -1, 0 or 1 movement
    # Small movements back and forth cancel out
    TRANSITIONS = (
        0, -1, 1, 0,
        1, 0, 0, -1,
        -1, 0, 0, 1,
        0, 1, -1, 0
    )

    def __init__(self, state):
        """Initialize decoding from a two-bit pin state (CLK * 2 + DT)

        The fitted encoder uses two valid transitions per step
        partial tracks unfinished steps; pending holds completed steps
        """
        self.state = state
        self.partial = 0
        self.pending = 0

    def update(self, state):
        """Process a new two-bit pin reading and update pending movement

        Opposite transitions cancel bounce. A simultaneous change of both
        pins discards the partial step as a missed reading. Completed steps
        accumulate in pending, limited to -1000 through 1000; return None
        """
        previous = self.state
        self.state = state
        if previous + state == 3:
            # Both pins changed at once, so a reading was missed
            self.partial = 0
            return

        self.partial += self.TRANSITIONS[previous * 4 + state]

        if self.partial >= 2:
            self.partial = 0
            if self.pending < 1000:
                self.pending += 1
        elif self.partial <= -2:
            self.partial = 0
            if self.pending > -1000:
                self.pending -= 1


class Encoder:
    """Capture Pico rotary pin interrupts and expose buffered knob movement"""

    def __init__(self):
        """Configure pull-up CLK/DT inputs and interrupts using config settings

        Create a Decoder using the current pin levels
        The panel handles the knob's push switch
        Requires MicroPython's machine module
        """
        import config
        from machine import Pin, disable_irq, enable_irq

        self.disable_irq = disable_irq
        self.enable_irq = enable_irq

        self.clk = Pin(config.ENCODER_CLK_GPIO, Pin.IN, Pin.PULL_UP)
        self.dt = Pin(config.ENCODER_DT_GPIO, Pin.IN, Pin.PULL_UP)
        self.decoder = Decoder(self.clk.value() * 2 + self.dt.value())

        self.handler = self._edge
        trigger = Pin.IRQ_RISING | Pin.IRQ_FALLING
        self.clk.irq(handler=self.handler, trigger=trigger, hard=True)
        self.dt.irq(handler=self.handler, trigger=trigger, hard=True)

    def _edge(self, pin):
        """Handle either pin's interrupt by feeding both levels to the decoder

        pin is supplied by MicroPython's interrupt callback and is unused
        """
        self.decoder.update(self.clk.value() * 2 + self.dt.value())

    def take(self):
        """Return and clear completed signed steps, preserving partial movement

        Briefly disable interrupts so reading and clearing pending is atomic,
        then restore the previous interrupt state even if an error occurs
        """
        # Pause interrupts while reading and clearing the stored turns
        state = self.disable_irq()

        try:
            steps = self.decoder.pending
            self.decoder.pending = 0
            return steps
        finally:
            self.enable_irq(state)

    def clear(self):
        """Discard completed and partial movement and resample the pin state

        Disable interrupts during the reset, then restore their prior state
        Used when changing screens so old turns do not edit a new bet
        """
        state = self.disable_irq()

        try:
            self.decoder.pending = 0
            self.decoder.partial = 0
            self.decoder.state = self.clk.value() * 2 + self.dt.value()
        finally:
            self.enable_irq(state)
