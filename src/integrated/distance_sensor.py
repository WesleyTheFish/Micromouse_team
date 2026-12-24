import time

import busio  # type: ignore
import vl53l4cx  # type: ignore

# What the sensor says about each measurement
GOOD_STATUS = (8, 9)  # a real distance (8 = very close)
NOTHING_THERE_STATUS = (4, 5, 7)  # too little light came back, so nothing is near


class DistanceSensor:
    def __init__(self, i2c, address=0x29, offset_cm=0):
        self.offset_cm = offset_cm  # how much too far this sensor reads
        self.sensor = vl53l4cx.VL53L4CX(i2c, address=address)  # if supported
        self.sensor.distance_mode = 1
        self.sensor.timing_budget = 50
        self.sensor.start_ranging()
        self.last_distance = None  # what see_wall() last measured, for printing
        self.last_status = None

    def get_distance(self):
        if self.sensor.data_ready:
            data = self.sensor.distance  # in cm
            self.sensor.clear_interrupt()
            # print(f"Distance sensor: {data}")
            return max(0, data - self.offset_cm)
        return -1

    def see_wall(self, limit_cm, timeout=0.5):
        """True if something is closer than limit_cm, False if not, None if it can't tell."""
        self.last_distance = None
        self.last_status = None
        # The waiting measurement may be from before the mouse moved, and the next one
        # may have started while it was moving, so throw both away
        skip = 2
        start = time.monotonic()
        while time.monotonic() - start < timeout:
            if not self.sensor.data_ready:
                continue
            status = self.sensor.range_status & 0x1F
            distance = max(0, self.sensor.distance - self.offset_cm)
            self.sensor.clear_interrupt()
            if skip > 0:
                skip -= 1
                continue
            self.last_distance = round(distance, 1)
            self.last_status = status
            if status in GOOD_STATUS:
                return distance < limit_cm
            if status in NOTHING_THERE_STATUS:
                return False
        return None
