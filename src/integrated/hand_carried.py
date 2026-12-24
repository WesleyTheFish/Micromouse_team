"""Test the sensors and the maze solver before the driving code exists.

The mouse reads its real sensors and decides where to go, but you do the moving:
it tells you what to do in the serial window and waits for Enter. The motors stay off.
"""

import assembly


class HandCarried(assembly.Assembly):
    def get_walls(self):
        walls = super().get_walls()
        for name, sensor, wall in (
            ("left", self.left_distance, walls[0]),
            ("front", self.front_distance, walls[1]),
            ("right", self.right_distance, walls[2]),
        ):
            answer = {True: "WALL", False: "open", None: "no reading"}[wall]
            print("  {}: {} ({} cm, status {})".format(
                name, answer, sensor.last_distance, sensor.last_status))
        return walls

    def turn_to_heading(self, heading):
        change = self._turn_needed(heading)
        side = "RIGHT" if change > 0 else "LEFT"
        input(">> Turn it {} about {:.0f} degrees, then press Enter: ".format(side, abs(change)))
        print("  Heading is off by {:.1f} degrees".format(self._turn_needed(heading)))
        return True

    def move_forward_distance(self, distance_mm):
        input(">> Move it forward {} mm (1 cell = 180), then press Enter: ".format(distance_mm))
        return True

    def _turn_needed(self, heading):
        """degrees from the way it faces now to `heading`, from -180 to 180"""
        return (heading - self.wait_for_heading() + 180) % 360 - 180
