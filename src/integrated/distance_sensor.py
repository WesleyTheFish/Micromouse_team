import time

import vl53l4cx  # type: ignore

# What the sensor says about each measurement
GOOD_STATUS = (8, 9)  # a real distance (8 = very close)
NO_WALL = 999  # cm, used when the sensor doesn't see a wall
WALL_SEEN_CM = 9  # closer than this counts as a wall of the cell the mouse is in
NOTHING_THERE_STATUS = (4, 5, 7)  # too little light came back, so nothing is near


class DistanceSensor:
    def __init__(self, i2c, address=0x29, offset_cm=0):
        self.offset_cm = offset_cm  # how much too far this sensor reads
        self.sensor = vl53l4cx.VL53L4CX(i2c, address=address)  # if supported
        self.sensor.distance_mode = 1
        self.sensor.timing_budget = 50
        self.sensor.start_ranging()
        self.latest = NO_WALL  # newest distance in cm

    def _read(self):
        """Returns (status, distance in cm), or None if no measurement is ready."""
        if not self.sensor.data_ready:
            return None
        status = self.sensor.range_status & 0x1F
        distance = max(0, self.sensor.distance - self.offset_cm)
        self.sensor.clear_interrupt()
        return status, distance

    def get_new(self):
        """Returns each measurement only once. The sensor finishes one about every 50 ms.

        Returns the distance in cm, NO_WALL (999) if it doesn't see a wall it can trust,
        or None if the sensor hasn't finished a new measurement since the last call.
        Use this when an old measurement would give a wrong answer, like for the wall
        ahead, which gets closer as the mouse drives."""
        reading = self._read()
        if reading is None:
            return None
        status, distance = reading
        return distance if status in GOOD_STATUS else NO_WALL

    def get_latest(self):
        """Always returns a distance, by repeating the last one until there is a new one.

        Returns the distance in cm, or NO_WALL (999) if it doesn't see a wall it can trust.
        Use this when a slightly old measurement is fine, like for the side walls, which
        stay about the same distance away as the mouse drives."""
        distance = self.get_new()
        if distance is not None:
            self.latest = distance
        return self.latest

    def see_wall(self, limit_cm, timeout=0.5):
        """Checks for a wall while the mouse is standing still.

        Waits for a fresh measurement, which takes up to `timeout` seconds. Returns True if
        something is closer than limit_cm, False if not, or None if it can't tell."""
        # The waiting measurement may be from before the mouse moved, and the next one
        # may have started while it was moving, so throw both away
        skip = 2
        start = time.monotonic()
        while time.monotonic() - start < timeout:
            reading = self._read()
            if reading is None:
                continue
            status, distance = reading
            if skip > 0:
                skip -= 1
                continue
            if status in GOOD_STATUS:
                self.latest = distance
                return distance < limit_cm
            if status in NOTHING_THERE_STATUS:
                self.latest = NO_WALL
                return False
        return None
