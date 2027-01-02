"""What the robot does in one run. Change this file to try things."""

from assembly import Assembly
from mouse import Mouse

# Made once, when this file loads. Its pins can't be set up twice, so keep it out of run()
robot = Assembly()


def run():
    # Place the mouse with its wheels in the middle of the start cell, not its body
    START = (0, 0)  # top left corner of the map, whichever real corner it is
    START_DIRECTION = 90  # facing right: outer walls behind it and on its left
    FINISH = [(2, 0)]
    MAZE_SIZE = 5

    # FINISH = [(7, 7), (8, 7), (7, 8), (8, 8)]
    # MAZE_SIZE = 16

    # Create a Mouse object
    mouse = Mouse(robot, START, START_DIRECTION, FINISH, MAZE_SIZE)

    # Explore the maze and find the best path
    path = mouse.solve_maze()

    if path is None:
        print("Stopped before finishing")
        return
    print(f"Best path is {len(path) - 1} moves: {path}")
    mouse.run_path(path)
