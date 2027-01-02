import time  # type: ignore

import adafruit_bno055  # type: ignore


def angle_difference(target, current):
    """Degrees from current to target, the short way around the circle.
    Positive = right, negative = left. From 350 to 10 is 20, not -340."""
    return (target - current + 180) % 360 - 180


class IMU:
    def __init__(self, i2c):
        self.i2c = i2c  # kept so code.py can free its pins, because the sensor hides it
        self.sensor = adafruit_bno055.BNO055_I2C(i2c)
        print("IMU successfully running")

    def getHeading(self):
        """Direction the mouse is facing, 0 to 360 degrees, increasing clockwise."""
        return self.sensor.euler[0]

    def get_accurate_heading(self, timeout=10):
        """Current heading, once two readings half a second apart agree.
        The IMU can read 0 or drift for a moment after it starts."""
        start = time.monotonic()
        last = self.getHeading()
        while time.monotonic() - start < timeout:
            time.sleep(0.5)
            heading = self.getHeading()
            if (
                heading is not None
                and last is not None
                and abs(angle_difference(heading, last)) < 1
            ):
                return heading
            last = heading
        raise RuntimeError("The IMU heading isn't steady")
