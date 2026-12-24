import board # type: ignore
import adafruit_bno055 # type: ignore
import busio # type: ignore


class IMU:    
    def __init__(self, i2c):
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
