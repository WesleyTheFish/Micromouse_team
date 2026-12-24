import math

import bitbangio
import board  # type: ignore
import busio
import distance_sensor
import encoder
import imu
import motor

# --- Motor power/speed ---
DEFAULT_POWER = 7000

# --- Drive geometry ---
WHEEL_DIAMETER_MM = 31.0  # rolling diameter, from three 17 inch rolls
COUNTS_PER_WHEEL_REV = 905  # left encoder, measured by hand-turning the wheel
MM_PER_COUNT = (math.pi * WHEEL_DIAMETER_MM) / COUNTS_PER_WHEEL_REV

# --- Walls ---
WALL_TARGET_CM = 5.2  # right sensor reading (corrected) with the mouse centered


class Assembly:
    def __init__(self):
        # Motors
        self.motor_right = motor.Motor("right", board.GP10, board.GP9, board.GP12)
        self.motor_left = motor.Motor("left", board.GP22, board.GP11, board.GP8)

        # Encoders
        self.right_encoder = encoder.Encoder(
            board.GP15, board.GP14
        )  # only one working signal
        self.left_encoder = encoder.Encoder(
            board.GP0, board.GP1, invert=True
        )  # counts down going forward

        # IMU
        # The original BNO055 breakout has SDA/SCL in the opposite order to the v2
        # board's IMU header, so SCL lands on GP26 and SDA on GP27. The I2C hardware
        # can't swap those pins, so use software I2C. The BNO055 stretches the clock,
        # so it needs a longer timeout than the 255 us default.
        imu_i2c = bitbangio.I2C(scl=board.GP26, sda=board.GP27, timeout=10000)
        self.imu = imu.IMU(imu_i2c)

        # Distance Sensors
        front_i2c = busio.I2C(scl=board.GP21, sda=board.GP20)  # I2C0 hardware
        left_i2c = bitbangio.I2C(scl=board.GP17, sda=board.GP16)  # software
        right_i2c = bitbangio.I2C(scl=board.GP3, sda=board.GP2)  # software

        self.front_distance = distance_sensor.DistanceSensor(
            front_i2c, address=0x29, offset_cm=1.6
        )
        self.left_distance = distance_sensor.DistanceSensor(
            left_i2c, address=0x29, offset_cm=1.6
        )
        self.right_distance = distance_sensor.DistanceSensor(
            right_i2c, address=0x29, offset_cm=2.1
        )

        # Get the initial heading from the IMU
        self.heading = self.imu.getHeading()  # Get the initial heading from the IMU

    def move_forward(self, speed=DEFAULT_POWER):
        self.motor_right.move_forward(speed + 350)
        self.motor_left.move_forward(speed)

    def stop_motors(self):
        self.motor_right.stop()
        self.motor_left.stop()
