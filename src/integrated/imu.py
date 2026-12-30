import time  # type: ignore

import adafruit_bno055  # type: ignore


class IMU:
    def __init__(self, i2c):
        self.i2c = i2c  # kept so code.py can free its pins, because the sensor hides it
        self.sensor = adafruit_bno055.BNO055_I2C(i2c)
        print("IMU successfully running")

    def getTemperature(self):
        return self.sensor.temperature

    def getAcceleration(self):
        return self.sensor.linear_acceleration

    def getGyroscope(self):
        return self.sensor.gyro

    def getMagnetometer(self):
        return self.sensor.magnetic

    def getEuler(self):
        return self.sensor.euler

    def getHeading(self):
        """Direction the mouse is facing, 0 to 360 degrees, increasing clockwise."""
        return self.sensor.euler[0]

    def getQuaternion(self):
        return self.sensor.quaternion

    def getGravity(self):
        return self.sensor.gravity

    def getLinearAcceleration(self):
        return self.sensor.linear_acceleration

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
                and abs((heading - last + 180) % 360 - 180) < 1
            ):
                return heading
            last = heading
        raise RuntimeError("The IMU heading isn't steady")
