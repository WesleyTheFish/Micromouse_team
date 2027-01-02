import math
import time

import bitbangio
import board  # type: ignore
import busio
import distance_sensor
import encoder
import imu
import motor
from forward_move import COLUMNS, ForwardMove
from pid import PID

# --- Motor power/speed ---
LEFT_EXTRA_POWER = 550  # the left motor is weaker, so it needs more to drive straight

# --- Recording (for tuning the PIDs) ---
RECORD = False  # True: print a table of what the PIDs did after every move
RECORD_EVERY = 0.03  # seconds between rows

# --- Turn Parameters ---
TURN_MAX = 15000  # fastest it's allowed to turn
TURN_TOLERANCE = 2  # degrees, how close is "close enough"
TURN_MAX_SPEED_STOP = 15  # degrees per second, slow enough to count as stopped

PID_KP = 200  # power per degree left to turn
PID_KI = 200  # power added each second, per degree left to turn
PID_KD = 15  # braking power per degree per second

PID_BASE = 5000  # always added, a bit less than it takes to move the mouse
PID_I_ZONE = 20  # degrees, I only builds up when it is closer than this
PID_I_MAX = 4000  # most power I may add

# --- Heading Fix Parameters (the IMU's heading can slip a few degrees in a turn) ---
HEADING_FIX = 0.7  # how much of the error to fix after each drive, 1 = all of it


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

        self.reset_heading()

        self.rows = []  # what the PIDs did during this move, see record()

    def drive(self, power, steer=0):
        """Runs both motors. Positive power drives forward, negative backward.
        Positive steer turns right, negative left."""
        left_extra = LEFT_EXTRA_POWER if power > 0 else -LEFT_EXTRA_POWER
        self.motor_right.set_power(power - steer)
        self.motor_left.set_power(power + left_extra + steer)

    def stop_motors(self):
        self.motor_right.stop()
        self.motor_left.stop()

    # --- Recording ---

    def record(self, *numbers):
        """Saves one row of the table, with the time first. Does nothing if RECORD is off."""
        now = time.monotonic()
        if RECORD and (not self.rows or now - self.rows[-1][0] >= RECORD_EVERY):
            row = [now]
            row.extend(numbers)
            self.rows.append(row)

    def print_record(self, columns):
        """Prints the table, then empties it. Only use it once the mouse has stopped."""
        if self.rows:
            print("time," + columns)
            for row in self.rows:
                print(",".join([f"{number:.2f}" for number in row]))
        self.rows = []

    # --- What the maze solver (mouse.py) uses ---

    def get_walls(self):
        """Looks left, ahead and right. Each is True (wall), False (open) or None (can't tell)."""
        left = self.left_distance.see_wall(distance_sensor.WALL_SEEN_CM)
        front = self.front_distance.see_wall(distance_sensor.WALL_SEEN_CM)
        right = self.right_distance.see_wall(distance_sensor.WALL_SEEN_CM)
        if RECORD:
            print("Left wall:", left, self.left_distance.latest, "cm")
            print("Front wall:", front, self.front_distance.latest, "cm")
            print("Right wall:", right, self.right_distance.latest, "cm")
        return (left, front, right)

    def reset_heading(self):
        """Makes the way the mouse faces now the direction to hold, and returns it.
        Use this after placing the mouse by hand, with the mouse standing still."""
        self.heading = self.imu.get_accurate_heading()  # the direction to hold
        self.heading_fix = 0  # degrees the IMU has slipped since then
        return self.heading

    def fix_heading(self, drifted_mm, distance_mm):
        """Corrects the heading after a drive. drifted_mm is how much farther right the
        mouse ended up than the IMU says it should have. If the heading was right, it's 0."""
        crooked = math.degrees(math.atan(drifted_mm / distance_mm))
        self.heading -= crooked * HEADING_FIX  # for the next drive
        self.heading_fix -= crooked * HEADING_FIX  # for the next turns
        if RECORD:
            print(f"Drove {crooked:.1f} degrees crooked, fix is {self.heading_fix:.1f}")

    def turn_to_heading_pid(self, heading, timeout=5):
        """Turns on the spot to face `heading` using PID. Returns True if it got there."""
        heading += self.heading_fix
        self.heading = heading
        start = time.monotonic()
        last_time = start
        last_error = None
        pid = PID(PID_KP, PID_KI, PID_KD, PID_I_MAX, PID_I_ZONE)
        output = 0
        try:
            while time.monotonic() - start < timeout:
                time.sleep(0.01)  # the IMU updates 100 times a second
                error = self.heading_error(heading)
                if error is None:
                    continue  # missed reading, try again

                # How fast it is turning, in degrees per second. Positive = right
                now = time.monotonic()
                dt = now - last_time
                if last_error is None:
                    turn_rate = 0
                else:
                    turn_rate = imu.angle_difference(last_error, error) / dt
                last_error = error
                last_time = now
                self.record(error, turn_rate, pid.i_power, output)

                if abs(error) < TURN_TOLERANCE:
                    self.stop_motors()  # close enough, let it slow down
                    pid.reset()
                    output = 0
                    if abs(turn_rate) < TURN_MAX_SPEED_STOP:
                        return True
                    continue

                output = pid.update(error, turn_rate, dt)
                power = int(min(TURN_MAX, PID_BASE + abs(output)))
                if output <= 0:
                    power = -power  # turn left
                self.motor_right.set_power(-power)
                self.motor_left.set_power(power)
            return False  # ran out of time
        finally:
            self.stop_motors()
            self.print_record("turn_error,turn_rate,i_power,output")

    def heading_error(self, heading):
        """Degrees left to turn. Positive = right, negative = left."""
        current = self.imu.getHeading()  # read the IMU
        if current is None:  # the IMU sometimes misses a reading
            return None
        return imu.angle_difference(heading, current)

    def move_forward_distance(self, distance_mm=180, timeout=5):
        """Drives distance_mm down the corridor. Returns True if it got there, or False if
        a wall was in the way. One PID controls the distance and another steers. The side
        walls tell it which way to lean to get back to the middle. It holds the heading of
        the last turn, so use reset_heading() first if you moved the mouse by hand."""
        move = ForwardMove(self, distance_mm)
        try:
            return move.run(timeout)
        finally:
            self.stop_motors()
            self.print_record(COLUMNS)
