"""Drives the mouse forward down the corridor. run() does one small job after another.

Assembly.move_forward_distance() makes a new ForwardMove for every move."""

import math
import time

from distance_sensor import NO_WALL, WALL_SEEN_CM
from pid import PID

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

# --- Heading Check Parameters (uses the side walls to see if the IMU's heading slipped) ---
HEADING_FIX_MM = 100  # only trust it after driving past side walls for this far

# The names of the numbers run() records, see record() in assembly.py
COLUMNS = "mm_left,speed,left,right,off_center,lean,angle,steer,i_power,output"


class ForwardMove:
    def __init__(self, robot, distance_mm):
        self.robot = robot
        self.distance_mm = distance_mm
        self.drive_pid = PID(DRIVE_KP, DRIVE_KI, DRIVE_KD, DRIVE_I_MAX, DRIVE_I_ZONE)
        self.steer_pid = PID(STEER_KP, STEER_KI, STEER_KD, STEER_I_MAX)

        robot.front_distance.get_new()  # throw away the old reading
        robot.left_encoder.reset()
        self.start = time.monotonic()
        self.last_time = self.start
        self.dt = 0  # seconds since the last time around the loop

        self.wheel_mm = 0  # how far the wheel has rolled
        self.traveled = 0  # mm along the corridor
        self.moved_right = 0  # mm it should have moved sideways, from the IMU
        self.speed = 0  # mm per second, positive = forward
        # degrees turned away from the corridor, positive = right
        self.angle = -(robot.heading_error(robot.heading) or 0)

        self.target = distance_mm  # mm, where to stop. A wall ahead can change it
        self.last_wall_at = None  # mm from the start to the wall ahead

        self.steer = 0
        self.output = 0  # power from the drive PID

        self.first_gap = None  # mm, see check_heading()
        self.first_gap_at = 0
        self.gap = 0
        self.gap_at = 0

    def run(self, timeout):
        """Returns True if it got there, or False if a wall was in the way or time ran out."""
        while time.monotonic() - self.start < timeout:
            # Sleep a bit so the encoder has time to count, and so we don't hammer the CPU
            time.sleep(0.01)

            self.measure_distance()
            self.find_stopping_point()
            mm_left = self.target - self.traveled  # negative = went too far
            off_center = self.find_off_center()
            lean = self.choose_lean(off_center, mm_left)
            self.check_heading(off_center)
            self.update_steering(lean)
            self.record(mm_left, off_center, lean)

            if abs(mm_left) < DRIVE_TOLERANCE:
                self.robot.stop_motors()  # close enough, let it slow down
                self.drive_pid.reset()
                self.output = 0
                if abs(self.speed) < DRIVE_MAX_SPEED_STOP:
                    self.fix_heading()
                    return self.target > self.distance_mm - FRONT_FIX_MM
            else:
                self.run_motors(mm_left)
        return False  # ran out of time

    # --- The jobs, in the order run() does them ---

    def measure_distance(self):
        """Works out how far it has gone and how fast it is going."""
        # Read the time together with the wheel, or the speed comes out wrong
        now = time.monotonic()
        wheel_mm = self.robot.left_encoder.distance_mm
        rolled = wheel_mm - self.wheel_mm
        self.wheel_mm = wheel_mm
        self.dt = now - self.last_time
        self.last_time = now

        # Only count the part of the driving that goes along the corridor
        last_traveled = self.traveled
        self.moved_right += rolled * math.sin(math.radians(self.angle))
        self.traveled += rolled * math.cos(math.radians(self.angle))

        new_speed = (self.traveled - last_traveled) / self.dt
        self.speed += (new_speed - self.speed) * DRIVE_SPEED_BLEND

    def find_stopping_point(self):
        """If there is a wall ahead, moves the target to the middle of the cell before it."""
        front_cm = self.robot.front_distance.get_new()
        if front_cm is None:
            return  # no new reading, so keep the same target

        self.target = self.distance_mm
        wall_at = self.traveled + front_cm * 10
        # A real wall stays in the same place while the mouse drives toward it
        if (
            front_cm < FRONT_SEEN_CM
            and self.last_wall_at is not None
            and abs(wall_at - self.last_wall_at) < FRONT_MATCH_MM
        ):
            # Readings jump around by a few mm, so only move part of the way to each
            # new one. Otherwise the mouse chases them back and forth
            wall_at = self.last_wall_at + (wall_at - self.last_wall_at) * FRONT_BLEND
            stop_at = max(0, wall_at - FRONT_CENTER_CM * 10)
            if stop_at < self.distance_mm + FRONT_FIX_MM:
                self.target = stop_at
        self.last_wall_at = wall_at

    def find_off_center(self):
        """How many cm the mouse is from the middle. Positive = too far left."""
        left = self.robot.left_distance.get_latest()
        right = self.robot.right_distance.get_latest()

        # At an opening, a sensor can still see the end of a wall that is farther away.
        # Both can't be walls of this corridor then, so only use the closer one
        if left + right > BOTH_WALLS_CM:
            if left > right:
                left = NO_WALL
            else:
                right = NO_WALL

        too_far_from_left = left - LEFT_CENTER_CM
        too_far_from_right = right - RIGHT_CENTER_CM
        if left < WALL_SEEN_CM and right < WALL_SEEN_CM:
            return (too_far_from_right - too_far_from_left) / 2
        if right < WALL_SEEN_CM:
            return too_far_from_right
        if left < WALL_SEEN_CM:
            return -too_far_from_left
        return 0  # no walls, so just drive straight

    def choose_lean(self, off_center, mm_left):
        """Degrees to lean toward the middle of the corridor. Positive = right."""
        if mm_left < CENTER_STOP_MM:
            return 0  # almost there, so straighten up
        return max(-CENTER_MAX, min(CENTER_MAX, off_center * CENTER_KP))

    def check_heading(self, off_center):
        """Compares how far sideways the walls and the IMU say it moved. Driving right should
        bring the right wall closer by the same amount, so the gap only changes if the
        IMU's heading is wrong."""
        sees_side_wall = (
            self.robot.left_distance.latest < WALL_SEEN_CM
            or self.robot.right_distance.latest < WALL_SEEN_CM
        )
        if not sees_side_wall:
            return
        self.gap = off_center * 10 + self.moved_right
        self.gap_at = self.traveled
        if self.first_gap is None:
            self.first_gap = self.gap
            self.first_gap_at = self.traveled

    def update_steering(self, lean):
        """Steers toward the lean. Positive steer turns right."""
        heading_error = self.robot.heading_error(self.robot.heading)
        if heading_error is None:
            return  # the IMU missed a reading, so keep the last steer
        last_angle = self.angle
        self.angle = -heading_error
        turn_rate = (self.angle - last_angle) / self.dt
        steer = self.steer_pid.update(lean - self.angle, turn_rate, self.dt)
        self.steer = int(max(-STEER_MAX, min(STEER_MAX, steer)))

    def record(self, mm_left, off_center, lean):
        """Saves these numbers if RECORD is on, in the same order as COLUMNS."""
        self.robot.record(
            mm_left,
            self.speed,
            self.robot.left_distance.latest,
            self.robot.right_distance.latest,
            off_center,
            lean,
            self.angle,
            self.steer,
            self.drive_pid.i_power,
            self.output,
        )

    def run_motors(self, mm_left):
        """Drives forward, rolls, or backs up."""
        self.output = self.drive_pid.update(mm_left, self.speed, self.dt)
        power = int(min(DRIVE_MAX, DRIVE_BASE + abs(self.output)))
        if self.output > 0:
            self.robot.drive(power, self.steer)
        elif mm_left > 0:  # too fast, so roll. Reversing here makes it jitter
            self.robot.stop_motors()
        else:  # it went too far, so back up
            self.robot.drive(-power, self.steer)

    def fix_heading(self):
        """At the end of the move, corrects the heading if it passed enough side wall."""
        checked_mm = self.gap_at - self.first_gap_at
        if self.first_gap is not None and checked_mm > HEADING_FIX_MM:
            self.robot.fix_heading(self.first_gap - self.gap, checked_mm)
