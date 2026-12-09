# Read turns of the rotary knob


class Decoder:
    # Each pair of old/new pin readings gives -1, 0 or 1 movement
    # Small movements back and forth cancel out
    TRANSITIONS = (0, -1, 1, 0, 1, 0, 0, -1,
                   -1, 0, 0, 1, 0, 1, -1, 0)

    def __init__(self, state=3, edges=4, reverse=False):
        if edges not in (2, 4):
            raise ValueError('ENCODER_EDGES_PER_STEP must be 2 or 4')
        self.state = state
        self.edges = edges
        self.direction = 1
        if reverse:
            self.direction = -1
        self.partial = 0
        self.pending = 0

    def update(self, state):
        previous = self.state
        self.state = state
        if previous + state == 3:
            # Both pins changed at once, so a reading was missed
            self.partial = 0
            return
        self.partial += self.TRANSITIONS[previous * 4 + state]
        if self.partial >= self.edges:
            self.partial = 0
            if -1000 <= self.pending + self.direction <= 1000:
                self.pending += self.direction
        elif self.partial <= -self.edges:
            self.partial = 0
            if -1000 <= self.pending - self.direction <= 1000:
                self.pending -= self.direction


class Encoder:
    def __init__(self):
        import config
        from machine import Pin, disable_irq, enable_irq
        self.disable_irq = disable_irq
        self.enable_irq = enable_irq
        self.clk = Pin(config.ENCODER_CLK_GPIO, Pin.IN, Pin.PULL_UP)
        self.dt = Pin(config.ENCODER_DT_GPIO, Pin.IN, Pin.PULL_UP)
        self.decoder = Decoder(self.clk.value() * 2 + self.dt.value(),
                               config.ENCODER_EDGES_PER_STEP, config.ENCODER_REVERSE)
        self.handler = self._edge
        trigger = Pin.IRQ_RISING | Pin.IRQ_FALLING
        self.clk.irq(handler=self.handler, trigger=trigger, hard=True)
        self.dt.irq(handler=self.handler, trigger=trigger, hard=True)

    def _edge(self, pin):
        self.decoder.update(self.clk.value() * 2 + self.dt.value())

    def take(self):
        # Pause interrupts while reading and clearing the stored turns
        state = self.disable_irq()
        try:
            steps = self.decoder.pending
            self.decoder.pending = 0
            return steps
        finally:
            self.enable_irq(state)

    def clear(self):
        state = self.disable_irq()
        try:
            self.decoder.pending = 0
            self.decoder.partial = 0
            self.decoder.state = self.clk.value() * 2 + self.dt.value()
        finally:
            self.enable_irq(state)
