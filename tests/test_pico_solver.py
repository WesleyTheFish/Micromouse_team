"""Runs the Pico's maze solver on a computer, in the practice maze from src/maze_solver.

    pip install colorama
    python tests/test_pico_solver.py
"""

import contextlib
import io
import os
import sys
import unittest

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")

# Both folders have a maze.py and a mouse.py, so load the practice maze, then forget those names
sys.path.insert(0, os.path.join(SRC, "maze_solver"))
from maze import Maze as PracticeMaze  # noqa: E402

for name in ("maze", "mouse", "cell", "wall"):
    sys.modules.pop(name, None)
sys.path[0] = os.path.join(SRC, "integrated")
import mouse  # noqa: E402
from maze import DIRECTIONS, STEP  # noqa: E402

FINISH_16 = [(7, 7), (8, 7), (7, 8), (8, 8)]
UP_HEADING = 213.4  # what the pretend IMU reads when the mouse faces "up"
SIDE_NAMES = {0: "top", 90: "right", 180: "bottom", 270: "left"}


class PretendRobot:
    """Stands in for Assembly. Fails the test if the mouse drives into a wall."""

    def __init__(self, key, start, direction, change_reading=None):
        self.key = key
        self.position = start
        self.direction = direction
        self.readings = 0
        self.moves = 0
        self.change_reading = change_reading or (lambda number, wall: wall)

    def is_blocked(self, direction):
        return getattr(self.key.cells[self.position], SIDE_NAMES[direction]).is_blocked

    def wait_for_heading(self):
        return (UP_HEADING + self.direction) % 360

    def get_walls(self):
        walls = []
        for turn in (270, 0, 90):
            wall = self.is_blocked((self.direction + turn) % 360)
            walls.append(self.change_reading(self.readings, wall))
            self.readings += 1
        return walls

    def turn_to_heading(self, heading):
        direction = round((heading - UP_HEADING) % 360) % 360
        assert direction in DIRECTIONS, direction
        self.direction = direction
        return True

    def move_forward_distance(self, distance_mm):
        assert distance_mm == 180
        assert not self.is_blocked(self.direction), "drove into a wall at %s" % (self.position,)
        step = STEP[self.direction]
        self.position = (self.position[0] + step[0], self.position[1] + step[1])
        self.moves += 1
        return True


def shortest(key, start, finish):
    """length of the true shortest route"""
    key.finish = finish
    key.update_weights()
    return key.cells[start].weight


def solve(size, start, direction, finish, change_reading=None):
    key = PracticeMaze(finish, size=size, key=True)
    robot = PretendRobot(key, start, direction, change_reading)
    with contextlib.redirect_stdout(io.StringIO()):
        solver = mouse.Mouse(robot, start, direction, finish, size, show_map=False)
        path = solver.solve_maze()
    return key, robot, solver, path


class PicoSolverTest(unittest.TestCase):
    def test_solves_from_every_corner(self):
        for start, direction in (((0, 15), 0), ((0, 0), 180), ((15, 0), 180), ((15, 15), 0)):
            with self.subTest(start=start):
                key, robot, solver, path = solve(16, start, direction, FINISH_16)
                self.assertEqual(robot.position, start)
                # It only knows the cells it visited, so it can miss a slightly shorter route
                self.assertLessEqual(len(path) - 1, shortest(key, start, FINISH_16) + 4)

                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertTrue(solver.run_path(path))
                self.assertIn(robot.position, FINISH_16)
                self.assertEqual(robot.position, solver.position)

    def test_small_maze(self):
        _, robot, _, path = solve(5, (0, 0), 90, [(4, 4)])
        self.assertEqual(path[0], (0, 0))
        self.assertEqual(path[-1], (4, 4))

    def test_survives_any_single_false_wall(self):
        total = solve(16, (0, 15), 0, FINISH_16)[1].readings
        for bad in range(total):
            with self.subTest(reading=bad):
                _, robot, _, path = solve(
                    16, (0, 15), 0, FINISH_16, lambda n, wall: True if n == bad else wall)
                self.assertIsNotNone(path)
                self.assertEqual(robot.position, (0, 15))

    def test_missing_readings_change_nothing(self):
        key = PracticeMaze([(4, 4)], size=5, key=True)
        solver = mouse.Mouse(PretendRobot(key, (0, 0), 90), (0, 0), 90, [(4, 4)], 5)
        solver.maze.set_wall((0, 0), 180, True)
        before = bytes(solver.maze.walls)
        solver.robot.get_walls = lambda: (None, None, None)
        solver.update_walls()
        self.assertEqual(bytes(solver.maze.walls), before)

    def test_stops_if_a_turn_or_drive_fails(self):
        for method in ("turn_to_heading", "move_forward_distance"):
            with self.subTest(method=method):
                key = PracticeMaze(FINISH_16, size=16, key=True)
                robot = PretendRobot(key, (0, 15), 0)
                setattr(robot, method, lambda value: False)
                with contextlib.redirect_stdout(io.StringIO()):
                    solver = mouse.Mouse(robot, (0, 15), 0, FINISH_16, show_map=False)
                    self.assertIsNone(solver.solve_maze())


if __name__ == "__main__":
    unittest.main()
