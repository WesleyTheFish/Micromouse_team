import math
import time

import bitbangio
import board  # type: ignore
import busio
import distance_sensor
import encoder
import imu
import motor

# --- Motor power/speed ---
DEFAULT_POWER = 7000
LEFT_EXTRA_POWER = 550  # the left motor is weaker, so it needs more to drive straight

# --- Recording (for tuning the PIDs) ---
RECORD = False  # True: print a table of what the PIDs did after every move
RECORD_EVERY = 0.03  # seconds between rows
DRIVE_COLUMNS = "mm_left,speed,left,right,off_center,lean,angle,steer,i_power,output"

# --- Turn Parameters ---
TURN_MIN = 7000  # lowest power that still turns the mouse
TURN_MAX = 15000  # fastest it's allowed to turn
TURN_TOLERANCE = 2  # degrees, how close is "close enough"
TURN_MAX_SPEED_STOP = 15  # degrees per second, slow enough to count as stopped

PID_KP = 200  # power per degree left to turn
PID_KI = 200  # power added each second, per degree left to turn
PID_KD = 15  # braking power per degree per second

PID_BASE = 5000  # always added, a bit less than it takes to move the mouse
PID_I_ZONE = 20  # degrees, I only builds up when it is closer than this
PID_I_MAX = 4000  # most power I may add

# --- Drive Parameters ---
DRIVE_KP = 50  # power per mm left to go
DRIVE_KI = 100  # power added each second, per mm left to go
DRIVE_KD = 8  # braking power per mm per second
DRIVE_BASE = 5000  # always added, a bit less than it takes to move the mouse
DRIVE_MAX = 9000  # fastest it's allowed to drive
DRIVE_I_ZONE = 20  # mm, I only builds up when it is closer than this
DRIVE_I_MAX = 4000  # most power I may add
DRIVE_TOLERANCE = 3  # mm, close enough to stop
DRIVE_SPEED_BLEND = 0.5  # smooths the speed, how far to move toward each new one
DRIVE_MAX_SPEED_STOP = 15  # mm per second, slow enough to count as stopped

# --- Steering Parameters (keeps it straight while driving) ---
STEER_KP = 400  # power per degree off course
STEER_KI = 400  # power added each second, per degree off course
STEER_KD = 40  # damping power per degree per second
STEER_I_MAX = 1500  # most power I may add
STEER_MAX = 4000  # most it may add to one wheel and take from the other

# --- Centering Parameters (keeps it in the middle of the corridor) ---
CENTER_KP = 3  # degrees to lean toward the middle, per cm off center
CENTER_MAX = 6  # degrees, most it may lean
CENTER_STOP_MM = 40  # this close to the end it stops leaning, so it ends up straight
LEFT_CENTER_CM = 5.0  # left reading with the mouse centered
RIGHT_CENTER_CM = 4.6  # right reading with the mouse centered
BOTH_WALLS_CM = 12.5  # left + right is about 9.6 between two walls, so more = opening

# --- Front Wall Parameters (stops in the middle of the cell before a wall) ---
# The mouse turns around its wheels, which are 1.7 cm behind its middle. So the wheels
# need to stop in the middle of the cell, not the middle of the mouse
FRONT_CENTER_CM = 3.7  # front reading with the wheels in the middle of the cell
FRONT_SEEN_CM = 30  # farther than this, ignore the front sensor
FRONT_MATCH_MM = 25  # two readings must put the wall in the same place, this closely
FRONT_BLEND = 0.5  # how far to move toward each new reading, 1 = all the way
FRONT_FIX_MM = 40  # a wall this close to the planned stop just corrects the distance

# --- Smooth Turn Parameters (90 degree curves on the final run, without stopping) ---
# The curve goes from the middle of one cell edge to the middle of the next
CURVE_MM = 149.4  # how long that is
CURVE_PUSH_MM = 80  # more = faster curves. Drives as if it had this far left to go
CURVE_ENTRY_PUSH_MM = 45  # the same, for slowing down just before the curve
# Front reading with the wheels on the edge of the cell before a wall, plus 1 because the
# mouse is rolling and the reading is a bit old. Lower = the curves start later
CURVE_FRONT_CM = 13.0
HALF_TRACK_MM = 37.5  # from the middle of the mouse to the middle of a wheel's tires

# --- Heading Fix Parameters (the IMU's heading can slip a few degrees in a turn) ---
HEADING_FIX = 0.7  # how much of the error to fix each time, 1 = all of it
HEADING_FIX_MM = 100  # only trust it after driving past side walls for this far
HEADING_FIX_EVERY_MM = 180  # on a drive of more than one cell, also fix it this often

# --- Drive geometry ---
WHEEL_DIAMETER_MM = 31.0  # rolling diameter, from three 17 inch rolls
COUNTS_PER_WHEEL_REV = 905  # left encoder, measured by hand-turning the wheel
MM_PER_COUNT = (math.pi * WHEEL_DIAMETER_MM) / COUNTS_PER_WHEEL_REV

# --- Walls Distances ---
WALL_SEEN_CM = 9  # closer than this counts as a wall of the cell the mouse is in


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

    def move_forward(self, speed=DEFAULT_POWER, steer=0):
        """Positive steer curves right, negative curves left."""
        self.motor_right.move_forward(speed - steer)
        self.motor_left.move_forward(speed + LEFT_EXTRA_POWER + steer)

    def move_backward(self, speed=DEFAULT_POWER, steer=0):
        """Same steer direction as move_forward, so the wheels swap: + and - trade places."""
        self.motor_right.move_backward(speed + steer)
        self.motor_left.move_backward(speed + LEFT_EXTRA_POWER - steer)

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
        left = self.left_distance.see_wall(WALL_SEEN_CM)
        front = self.front_distance.see_wall(WALL_SEEN_CM)
        right = self.right_distance.see_wall(WALL_SEEN_CM)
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
        self.rolled_past = 0  # mm past the end of the last move, if it kept rolling
        return self.heading

    def fix_heading(self, drifted_mm, distance_mm):
        """Corrects the heading from the side walls. drifted_mm is how much farther right the
        mouse ended up than the IMU says it should have. If the heading was right, it's 0."""
        crooked = math.degrees(math.atan(drifted_mm / distance_mm))
        self.heading -= crooked * HEADING_FIX  # for driving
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
        i_power = 0  # power built up by I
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
                    turn_rate = ((last_error - error + 180) % 360 - 180) / dt
                    if error * last_error < 0:
                        i_power = 0  # it crossed the target, so start I again
                last_error = error
                last_time = now
                self.record(error, turn_rate, i_power, output)

                if abs(error) < TURN_TOLERANCE:
                    self.stop_motors()  # close enough, let it slow down
                    i_power = 0
                    output = 0
                    if abs(turn_rate) < TURN_MAX_SPEED_STOP:
                        return True
                    continue

                # I: the longer it is stuck near the target, the harder it pushes
                if abs(error) < PID_I_ZONE:
                    i_power += error * PID_KI * dt
                    i_power = max(-PID_I_MAX, min(PID_I_MAX, i_power))

                output = error * PID_KP + i_power - turn_rate * PID_KD  # P + I + D
                power = int(min(TURN_MAX, PID_BASE + abs(output)))
                if output > 0:  # turn right
                    self.motor_right.move_backward(power)
                    self.motor_left.move_forward(power)
                else:  # turn left
                    self.motor_right.move_forward(power)
                    self.motor_left.move_backward(power)
            return False  # ran out of time
        finally:
            self.stop_motors()
            self.print_record("turn_error,turn_rate,i_power,output")

    def heading_error(self, heading):
        """Degrees left to turn. Positive = right, negative = left."""
        current = self.imu.getHeading()  # read the IMU
        if current is None:  # the IMU sometimes misses a reading
            return None
        return (heading - current + 180) % 360 - 180

    def off_center(self):
        """How many cm the mouse is from the middle. Positive = too far left."""
        left = self.left_distance.get_latest()
        right = self.right_distance.get_latest()

        # At an opening, a sensor can still see the end of a wall that is farther away.
        # Both can't be walls of this corridor then, so only use the closer one
        if left + right > BOTH_WALLS_CM:
            if left > right:
                left = distance_sensor.NO_WALL
            else:
                right = distance_sensor.NO_WALL

        too_far_from_left = left - LEFT_CENTER_CM
        too_far_from_right = right - RIGHT_CENTER_CM
        if left < WALL_SEEN_CM and right < WALL_SEEN_CM:
            return (too_far_from_right - too_far_from_left) / 2
        if right < WALL_SEEN_CM:
            return too_far_from_right
        if left < WALL_SEEN_CM:
            return -too_far_from_left
        return 0  # no walls, so just drive straight

    def sees_side_wall(self):
        """True if there was a wall on the left or right in the latest readings."""
        return (
            self.left_distance.latest < WALL_SEEN_CM
            or self.right_distance.latest < WALL_SEEN_CM
        )

    def smooth_turn(self, heading, timeout=3):
        """Curves 90 degrees to face `heading` without stopping. Returns True if it got there,
        with the motors still on. Start it at the edge of a cell, with the mouse rolling. It
        ends at the edge of the next cell."""
        heading += self.heading_fix
        turn = (heading - self.heading + 180) % 360 - 180  # 90 = right, -90 = left
        side = 1 if turn > 0 else -1
        old_heading = self.heading
        self.heading = heading

        self.left_encoder.reset()
        start = time.monotonic()
        last_time = start
        last_traveled = self.rolled_past
        last_off_course = 0
        velocity = 0
        turned = 0  # degrees, positive = right
        rolling = False  # True: leave the motors on at the end
        try:
            while time.monotonic() - start < timeout:
                time.sleep(0.01)
                now = time.monotonic()
                wheel_mm = self.left_encoder.position * MM_PER_COUNT
                heading_error = self.heading_error(old_heading)
                if heading_error is not None:  # if missed, keep the last angle
                    turned = -heading_error

                # The left wheel is on the outside of a right turn, so it drives farther than
                # the middle of the mouse. In a left turn it is on the inside
                traveled = (
                    self.rolled_past + wheel_mm - math.radians(turned) * HALF_TRACK_MM
                )
                if traveled >= CURVE_MM:
                    self.rolled_past = traveled - CURVE_MM
                    rolling = True
                    return True

                dt = now - last_time
                new_velocity = (traveled - last_traveled) / dt
                velocity += (new_velocity - velocity) * DRIVE_SPEED_BLEND
                last_traveled = traveled
                last_time = now

                # The angle it should be at by now. It changes slowly at both ends of the
                # curve, because the motors can't start or stop turning at once
                part = math.pi * traveled / CURVE_MM
                goal = side * 45 * (1 - math.cos(part))

                # Steering: follow the curve. Positive steer turns right
                off_course = goal - turned
                change = (off_course - last_off_course) / dt
                last_off_course = off_course
                steer = off_course * STEER_KP + change * STEER_KD
                steer = int(max(-STEER_MAX, min(STEER_MAX, steer)))

                output = CURVE_PUSH_MM * DRIVE_KP - velocity * DRIVE_KD
                power = int(min(DRIVE_MAX, DRIVE_BASE + max(0, output)))
                self.move_forward(power, steer)
                self.record(
                    CURVE_MM - traveled,
                    velocity,
                    self.left_distance.latest,
                    self.right_distance.latest,
                    0,
                    goal,
                    turned,
                    steer,
                    0,
                    output,
                )
            return False  # ran out of time
        finally:
            if not rolling:
                self.stop_motors()
                self.print_record(DRIVE_COLUMNS)

    def move_forward_distance(self, distance_mm=180, keep_rolling=False):
        """Drives distance_mm down the corridor. Returns True if it got there, or False if
        a wall was in the way. One PID controls the distance and another steers. The side
        walls tell it which way to lean to get back to the middle. It holds the heading of
        the last turn, so use reset_heading() first if you moved the mouse by hand.

        keep_rolling=True ends at the edge of a cell with the motors still on, so call
        smooth_turn() right after it."""
        self.front_distance.get_new()  # throw away the old reading
        self.left_encoder.reset()
        start = time.monotonic()
        timeout = 4 + distance_mm / 180  # seconds, so 5 for one cell
        last_time = start
        last_error = distance_mm
        target = distance_mm  # mm, where to stop. A wall ahead can change it
        last_wall_at = None  # mm from the start to the wall ahead

        velocity = 0
        i_power = 0  # power built up by I
        last_wheel_mm = 0
        traveled = self.rolled_past  # mm along the corridor
        last_traveled = traveled
        self.rolled_past = 0
        # degrees turned away from the corridor, positive = right
        angle = -(self.heading_error(self.heading) or 0)
        last_angle = angle

        moved_right = 0  # mm it should have moved sideways, from the IMU
        first_gap = None  # mm, see "Heading check" below

        steer_i = 0  # steering power built up by I
        steer = 0
        output = 0

        front_cm_at_stop = CURVE_FRONT_CM if keep_rolling else FRONT_CENTER_CM
        rolling = False  # True: leave the motors on at the end
        try:
            while time.monotonic() - start < timeout:
                # Sleep a bit so the encoder has time to count, and so we don't hammer the CPU
                time.sleep(0.01)

                # Read the time together with the wheel, or the speed comes out wrong
                now = time.monotonic()

                # Only count the part of the driving that goes along the corridor
                wheel_mm = self.left_encoder.position * MM_PER_COUNT
                moved_right += (wheel_mm - last_wheel_mm) * math.sin(
                    math.radians(angle)
                )
                traveled += (wheel_mm - last_wheel_mm) * math.cos(math.radians(angle))
                last_wheel_mm = wheel_mm

                # Front wall: stop in the middle of the cell before it.
                # A real wall stays in the same place while the mouse drives toward it
                front_cm = self.front_distance.get_new()
                if front_cm is not None:
                    wall_at = traveled + front_cm * 10
                    target = distance_mm
                    if (
                        front_cm < FRONT_SEEN_CM
                        and last_wall_at is not None
                        and abs(wall_at - last_wall_at) < FRONT_MATCH_MM
                    ):
                        # Readings jump around by a few mm, so only move part of the way
                        # to each new one. Otherwise the mouse chases them back and forth
                        wall_at = last_wall_at + (wall_at - last_wall_at) * FRONT_BLEND
                        stop_at = max(0, wall_at - front_cm_at_stop * 10)
                        if stop_at < distance_mm + FRONT_FIX_MM:
                            target = stop_at
                    last_wall_at = wall_at

                error = target - traveled  # mm left to go, negative = went too far

                # How fast it is driving, in mm per second. Positive = forward
                dt = now - last_time
                new_velocity = (traveled - last_traveled) / dt
                velocity += (new_velocity - velocity) * DRIVE_SPEED_BLEND
                last_traveled = traveled

                # Reset I term if it crossed the target
                if error * last_error < 0:
                    i_power = 0  # it crossed the target, so start I again
                last_error = error
                last_time = now

                # Centering: lean toward the middle of the corridor
                off_center = self.off_center()
                lean = off_center * CENTER_KP  # degrees, positive = right
                lean = max(-CENTER_MAX, min(CENTER_MAX, lean))
                if error < CENTER_STOP_MM:
                    lean = 0  # almost there, so straighten up

                # Heading check: driving right should bring the right wall closer by the same
                # amount, so this gap only changes if the IMU's heading is wrong
                if self.sees_side_wall():
                    gap = off_center * 10 + moved_right
                    gap_at = traveled
                    if first_gap is None:
                        first_gap = gap
                        first_gap_at = traveled
                    elif gap_at - first_gap_at > HEADING_FIX_EVERY_MM:
                        # A long drive can't wait until the end to fix a wrong heading
                        self.fix_heading(first_gap - gap, gap_at - first_gap_at)
                        first_gap = gap
                        first_gap_at = gap_at

                # Steering PID: positive steer turns right, toward the lean
                heading_error = self.heading_error(self.heading)
                if heading_error is not None:  # if missed, keep the last steer
                    angle = -heading_error
                    turn_rate = (angle - last_angle) / dt
                    last_angle = angle
                    off_course = lean - angle

                    steer_i += off_course * STEER_KI * dt
                    steer_i = max(-STEER_I_MAX, min(STEER_I_MAX, steer_i))

                    # Calculate steering correction using PID formula
                    steer = off_course * STEER_KP + steer_i - (turn_rate * STEER_KD)
                    steer = int(max(-STEER_MAX, min(STEER_MAX, steer)))

                self.record(
                    error,
                    velocity,
                    self.left_distance.latest,
                    self.right_distance.latest,
                    off_center,
                    lean,
                    angle,
                    steer,
                    i_power,
                    output,
                )

                blocked = target <= distance_mm - FRONT_FIX_MM  # a wall is in the way
                push = 0  # mm to aim past the target, so it gets there with speed
                if keep_rolling and not blocked:
                    push = CURVE_ENTRY_PUSH_MM

                if push > 0 and error <= 0:  # at the start of the curve
                    if first_gap is not None and gap_at - first_gap_at > HEADING_FIX_MM:
                        self.fix_heading(first_gap - gap, gap_at - first_gap_at)
                    self.rolled_past = -error
                    rolling = True
                    return True

                # check if it is close enough to the target, and slow enough to count as stopped
                if push == 0 and abs(error) < DRIVE_TOLERANCE:
                    self.stop_motors()  # close enough, let it slow down
                    i_power = 0
                    output = 0
                    if abs(velocity) < DRIVE_MAX_SPEED_STOP:
                        if (
                            first_gap is not None
                            and gap_at - first_gap_at > HEADING_FIX_MM
                        ):
                            self.fix_heading(first_gap - gap, gap_at - first_gap_at)
                        return not blocked
                    continue

                # I: the longer it is stuck near the target, the harder it pushes
                if abs(error) < DRIVE_I_ZONE:
                    i_power += error * DRIVE_KI * dt
                    i_power = max(-DRIVE_I_MAX, min(DRIVE_I_MAX, i_power))

                # P + I + D
                output = (error + push) * DRIVE_KP + i_power - velocity * DRIVE_KD
                power = int(min(DRIVE_MAX, DRIVE_BASE + abs(output)))
                if output > 0:
                    self.move_forward(power, steer)
                elif error > 0:  # too fast, so roll. Reversing here makes it jitter
                    self.stop_motors()
                else:  # it went too far, so back up
                    self.move_backward(power, steer)
            return False  # ran out of time
        finally:
            if not rolling:
                self.stop_motors()
                self.print_record(DRIVE_COLUMNS)
