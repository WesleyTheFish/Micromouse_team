import rotaryio


class Encoder:
    def __init__(self, pin_a, pin_b, invert=False):
        # divisor=1: one count per quadrature edge (default is 4, one per detent, too coarse here)
        self._enc = rotaryio.IncrementalEncoder(pin_a, pin_b, divisor=1)
        self._sign = -1 if invert else 1
        self._offset = 0

    @property
    def position(self):
        """Signed tick count since last reset."""
        return self._sign * self._enc.position - self._offset

    def reset(self):
        self._offset = self._sign * self._enc.position
