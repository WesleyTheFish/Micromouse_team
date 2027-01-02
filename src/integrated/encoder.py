import math

import rotaryio

WHEEL_DIAMETER_MM = 31.0  # rolling diameter, from three 17 inch rolls
COUNTS_PER_WHEEL_REV = 905  # left encoder, measured by hand-turning the wheel
MM_PER_COUNT = (math.pi * WHEEL_DIAMETER_MM) / COUNTS_PER_WHEEL_REV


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

    @property
    def distance_mm(self):
        """How far the wheel has rolled since last reset, in mm."""
        return self.position * MM_PER_COUNT

    def reset(self):
        self._offset = self._sign * self._enc.position
