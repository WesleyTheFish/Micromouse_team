"""Decides where the mouse goes. It has no pins or motors in it.

Everything physical goes through `robot`, which must have these five methods
(see Assembly in assembly.py):
    reset_heading()                  -> IMU heading in degrees, once it is steady
    get_walls()                      -> (left, front, right): True, False, or None if unsure
    turn_to_heading_pid(heading)     -> True if it worked
    move_forward_distance(mm)        -> True if it worked. With keep_rolling=True it
                                        doesn't stop at the end
    smooth_turn(heading)             -> True if it worked. A 90 degree curve that starts
                                        and ends rolling, at the edge of a cell
"""

from maze import DIRECTION_NAMES, DIRECTIONS, Maze

CELL_MM = 180  # one maze cell, center to center
MAX_LOOKS = 8  # give up after deciding this many times without leaving a cell
MAX_RESTARTS = 5  # how many times it may throw away its map and look again


class Mouse:
    def __init__(self, robot, start, direction, finish, size=16, show_map=True):
        self.robot = robot
        self.start = start
        self.finish = finish
        self.position = start
        self.direction = direction  # which way the mouse faces on the map
        self.maze = Maze(finish, size)
        self.show_map = show_map
        self.restarts = 0

        # The IMU's 0 is not the maze's "up", so work out what the IMU reads for "up"
        self.up_heading = (robot.reset_heading() - direction) % 360

    def solve_maze(self):
        """explores to the finish and back. Returns the shorter path, or None if it got stuck"""
        path_there = self.explore(self.finish)
        if path_there is None:
            return None
        path_back = self.explore([self.start])
        if path_back is None:
            return None

        # takes the 2 paths the mouse took and finds the shortest option to get from start to finish
        path_back.reverse()  # now it also runs from start to finish
        path_there = self.smooth_path(path_there)
        path_back = self.smooth_path(path_back)
        return path_back if len(path_back) < len(path_there) else path_there

    def explore(self, goal):
        """drives to the nearest goal cell, mapping walls on the way. Returns the cells visited"""
        self.maze.finish = goal
        path = [self.position]
        looks = 0

        while self.position not in goal:
            self.update_walls()
            self.maze.update_weights()
            if self.show_map:
                self.maze.print_maze(self.position, self.direction)

            direction = self.find_next_move()
            if direction is None:
                # A wall that isn't really there can cut off every route, so look again
                if self.restarts == MAX_RESTARTS:
                    print("No route from", self.position)
                    return None
                self.restarts += 1
                print("No route, so forgetting the walls and looking again")
                self.maze.forget_walls()
                continue

            looks += 1
            if looks > MAX_LOOKS:
                print("Stuck at", self.position)
                return None

            if direction != self.direction:
                if not self.turn(direction):
                    return None
                # The front sensor now sees the wall we are about to drive at
                self.update_walls()
                if self.maze.has_wall(self.position, direction):
                    continue

            if not self.move():
                return None
            path.append(self.position)
            looks = 0
        return path

    def run_path(self, path):
        """drives a known path without looking for walls. Cells in a straight line are
        one long drive, and it curves through the corners, so it only stops at the end"""
        straights = self.find_straights(path)
        for i in range(len(straights)):
            direction, cells = straights[i]
            distance = cells * CELL_MM
            last = i == len(straights) - 1

            if i == 0:  # standing still, so turn on the spot
                if direction != self.direction and not self.turn(direction):
                    return False
            else:
                if not self.robot.smooth_turn((self.up_heading + direction) % 360):
                    print("Smooth turn failed at", self.position)
                    return False
                self.direction = direction
                distance -= CELL_MM / 2  # the curve ended half a cell further
            if not last:
                distance -= CELL_MM / 2  # the next curve starts half a cell early

            # Two corners in a row have no straight part between them
            if distance > 0 and not self.robot.move_forward_distance(
                distance, keep_rolling=not last
            ):
                print("Drive failed at", self.position)
                return False
            for _ in range(cells):
                self.position = self.maze.neighbor(self.position, direction)
        print("Now at", self.position, "facing", DIRECTION_NAMES[self.direction])
        return True

    def find_straights(self, path):
        """turns a path into a list of [direction, number of cells to drive]"""
        straights = []
        for i in range(len(path) - 1):
            for direction in DIRECTIONS:
                if self.maze.neighbor(path[i], direction) == path[i + 1]:
                    break
            if straights and straights[-1][0] == direction:
                straights[-1][1] += 1  # same way as the last cell, so make it longer
            else:
                straights.append([direction, 1])
        return straights

    def smooth_path(self, path):
        """cuts out loops, and stops at the first finish cell"""
        smooth = []
        for cell in path:
            if cell in smooth:
                smooth = smooth[: smooth.index(cell)]
            smooth.append(cell)
            if cell in self.finish:
                break
        return smooth

    def update_walls(self):
        """looks left, ahead and right, and adds what it sees to the map"""
        left, front, right = self.robot.get_walls()
        for turn, blocked in ((270, left), (0, front), (90, right)):
            if blocked is not None:  # None = no reading, so keep what we already know
                self.maze.set_wall(
                    self.position, (self.direction + turn) % 360, blocked
                )

    def find_next_move(self):
        """direction of the open neighbor closest to the finish, or None if there is no route.
        On a tie it goes straight, because turning is slow."""
        best = None
        best_weight = self.maze.unreachable
        for direction in DIRECTIONS:
            if self.maze.has_wall(self.position, direction):
                continue
            weight = self.maze.weight(self.maze.neighbor(self.position, direction))
            if weight < best_weight or (
                weight == best_weight
                and best is not None
                and direction == self.direction
            ):
                best = direction
                best_weight = weight
        return best

    def turn(self, direction):
        """turns to face a map direction"""
        if not self.robot.turn_to_heading_pid((self.up_heading + direction) % 360):
            print("Turn failed at", self.position)
            return False
        self.direction = direction
        return True

    def move(self):
        """drives one cell forward. The position only changes if the drive worked"""
        if not self.robot.move_forward_distance(CELL_MM):
            print("Drive failed at", self.position)
            return False
        self.position = self.maze.neighbor(self.position, self.direction)
        print("Now at", self.position, "facing", DIRECTION_NAMES[self.direction])
        return True
