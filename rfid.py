"""Read ISO 14443A card UIDs with an RC522; never read/write card memory.

Register definitions: NXP MFRC522 data sheet, revision 3.9.
Present one card at a time. Supports 4, 7 and 10 byte UIDs.
"""

import config


def crc_a(data):
    """Return the two CRC-A checksum bytes for an iterable of byte values

    Use the ISO 14443A initial value 0x6363 and return low byte first, as
    needed when building or checking the reader's card-selection messages
    """
    crc = 0x6363
    for value in data:
        value ^= crc & 0xFF
        value ^= (value << 4) & 0xFF
        crc = ((crc >> 8) ^ (value << 8) ^ (value << 3) ^ (value >> 4)) & 0xFFFF

    return bytes((crc & 0xFF, crc >> 8))


class RC522:
    """Read card UIDs over Pico SPI, with helpers for one event per card tap"""

    def __init__(self):
        """Validate configured pins, initialize SPI, and enable the antenna

        Use SoftSPI when RFID_SPI_BUS is None, otherwise hardware SPI
        Requires MicroPython's machine module. Raise ValueError for invalid
        or repeated RFID pins, or OSError if the version register indicates
        an unresponsive reader. Store the detected version in self.version
        """
        from machine import Pin, SPI, SoftSPI
        from time import sleep_ms, ticks_ms, ticks_diff

        self.sleep = sleep_ms
        self.ticks = ticks_ms
        self.diff = ticks_diff

        self._last_poll = None
        self._held = False
        self._misses = 0
        pins = (
            config.RFID_SCK_GPIO,
            config.RFID_MOSI_GPIO,
            config.RFID_MISO_GPIO,
            config.RFID_CS_GPIO,
            config.RFID_RST_GPIO
        )
        for pin in pins:
            if type(pin) is not int or not 0 <= pin <= 28:
                raise ValueError('Set all five RFID GP numbers in config.py')

        if len(set(pins)) != len(pins):
            raise ValueError('RFID pins must be distinct')

        self.cs = Pin(config.RFID_CS_GPIO, Pin.OUT, value=1)
        self.rst = Pin(config.RFID_RST_GPIO, Pin.OUT, value=0)
        sck = Pin(pins[0])
        mosi = Pin(pins[1])
        miso = Pin(pins[2])

        if config.RFID_SPI_BUS is None:
            self.spi = SoftSPI(
                baudrate=100000, polarity=0, phase=0,
                sck=sck, mosi=mosi, miso=miso
            )
        else:
            self.spi = SPI(
                config.RFID_SPI_BUS, baudrate=100000, polarity=0,
                phase=0, sck=sck, mosi=mosi, miso=miso
            )

        sleep_ms(10)
        self.rst.value(1)
        sleep_ms(50)
        self.version = self.read_reg(0x37)
        if self.version in (0x00, 0xFF):
            raise OSError('RC522 not responding; check 3.3V, GND and SPI wiring')

        self.write_reg(0x01, 0x0F)  # Soft reset
        sleep_ms(50)
        self.write_reg(0x2A, 0x8D)  # Auto timer, approximately 25ms timeout
        self.write_reg(0x2B, 0x3E)
        self.write_reg(0x2C, 0)
        self.write_reg(0x2D, 30)
        self.write_reg(0x15, 0x40)  # 100% ASK
        self.write_reg(0x11, 0x3D)
        self.write_reg(0x14, self.read_reg(0x14) | 0x03)  # Antenna on

    def write_reg(self, address, value):
        """Write one byte to an RC522 register address over SPI

        Assert chip select for the transfer and release it even on error
        """
        self.cs.value(0)
        try:
            self.spi.write(bytes(((address << 1) & 0x7E, value)))
        finally:
            self.cs.value(1)

    def read_reg(self, address):
        """Read and return one integer byte from an RC522 register over SPI

        Release chip select even if the transfer raises an exception
        """
        self.cs.value(0)

        try:
            self.spi.write(bytes((((address << 1) & 0x7E) | 0x80,)))
            return self.spi.read(1)[0]
        finally:
            self.cs.value(1)

    def exchange(self, data, last_bits=0):
        """Transmit card-command bytes and wait for a response through the RC522

        Args:
            data: Bytes to write into the transmit FIFO (hardware byte buffer)
            last_bits: Valid bits in the final transmitted byte; 0 means all 8

        Return (received_bytes, valid_bit_count), or None on a reader timeout,
        a 100 ms software timeout, a detected protocol error, or an invalid
        receive length. Always stop the command and restore bit framing
        """
        self.write_reg(0x01, 0)  # Idle
        self.write_reg(0x04, 0x7F)  # Clear IRQ flags
        self.write_reg(0x0A, 0x80)  # Flush FIFO
        for value in data:
            self.write_reg(0x09, value)

        self.write_reg(0x0D, last_bits)
        self.write_reg(0x01, 0x0C)  # Transceive
        self.write_reg(0x0D, 0x80 | last_bits)
        start = self.ticks()

        try:
            while True:
                irq = self.read_reg(0x04)
                if irq & 0x30:
                    break

                if irq & 1 or self.diff(self.ticks(), start) >= 100:
                    return None

            if self.read_reg(0x06) & 0x1B:  # Overflow, collision, parity, protocol
                return None

            count = self.read_reg(0x0A)
            if not 0 < count <= 64:
                return None

            data = bytes(self.read_reg(0x09) for _ in range(count))
            bits = self.read_reg(0x0C) & 7
            if bits:
                total_bits = (count - 1) * 8 + bits
            else:
                total_bits = count * 8

            return data, total_bits
        finally:
            self.write_reg(0x0D, last_bits)
            self.write_reg(0x01, 0)

    def read_uid(self):
        """Attempt one card detection and return its uppercase hexadecimal UID

        Wake the card, check each selection level's checksums, and assemble
        a 4-, 7-, or 10-byte UID without separators. Halt the selected card
        before returning. Return None when no valid response is obtained
        This method can reread a held card; poll_card suppresses repeated taps
        """
        # WUPA also detects a previously selected/halted card still in range
        reply = self.exchange(b'\x52', 7)
        if reply is None or reply[1] != 16:
            return None

        uid = bytearray()

        for level in (0x93, 0x95, 0x97):
            reply = self.exchange(bytes((level, 0x20)))
            if reply is None or reply[1] != 40:
                return None

            block = reply[0]
            if block[0] ^ block[1] ^ block[2] ^ block[3] != block[4]:
                return None

            command = bytes((level, 0x70)) + block
            selected = self.exchange(command + crc_a(command))
            if selected is None or selected[1] != 24:
                return None

            sak = selected[0]
            if crc_a(sak[:1]) != sak[1:]:
                return None

            cascade = bool(sak[0] & 4)

            if cascade:
                if block[0] != 0x88 or level == 0x97:
                    return None

                uid.extend(block[1:4])
            else:
                uid.extend(block[:4])
                halt = b'\x50\x00'
                self.exchange(halt + crc_a(halt))
                return ''.join('{:02X}'.format(value) for value in uid)

        return None

    def poll_card(self):
        """Return a UID once per detected tap, or None when there is no new tap

        Attempt reads at least 80 ms apart and suppress further detections
        until three consecutive reads find no card. This does not wait for
        a card to arrive or be removed, but each read uses timed SPI exchanges
        """
        # Report each tap once, even if the card is held against the reader
        now = self.ticks()
        if self._last_poll is not None and self.diff(now, self._last_poll) < 80:
            return None

        self._last_poll = now
        uid = self.read_uid()

        if uid is None:
            self._misses += 1
            if self._misses >= 3:
                self._held = False
                self._misses = 3
        else:
            self._misses = 0
            if not self._held:
                self._held = True
                return uid

        return None

    def wait_for_card(self):
        """Block until a card is read and removed, then return its UID string

        Retry absent cards every 50 ms. After detection, require three
        consecutive missing reads 100 ms apart before returning. Ctrl+C can
        interrupt the wait; this helper does not use poll_card's tap state
        """
        # Wait for a tap and removal before returning the card ID
        while True:
            uid = self.read_uid()

            if uid is not None:
                misses = 0

                while misses < 3:
                    self.sleep(100)
                    if self.read_uid() is None:
                        misses += 1
                    else:
                        misses = 0

                return uid

            self.sleep(50)


def main():
    """Run the standalone Pico reader test until interrupted with Ctrl+C

    Print the reader version, then each UID after a complete tap and removal
    """
    reader = RC522()
    print('RC522 version: 0x{:02X}'.format(reader.version))
    print('Tap one card, then remove it. Ctrl+C stops the test.')
    while True:
        print('Card UID:', reader.wait_for_card())


if __name__ == '__main__':
    main()
