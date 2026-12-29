"""What the robot does in one run. Change this file to try things."""

from mouse import Mouse


def run(robot):
    # To solve the maze instead:
    START = (0, 15)  # bottom left corner
    START_DIRECTION = 0  # facing up, away from the bottom wall
    FINISH = [(7, 7), (8, 7), (7, 8), (8, 8)]
    MAZE_SIZE = 16

    # Create a Mouse object
    mouse = Mouse(robot, START, START_DIRECTION, FINISH, MAZE_SIZE)

    # Explore the maze and find the best path
    path = mouse.solve_maze()

    if path is None:
        print("Stopped before finishing")
        return
    print(f"Best path is {len(path) - 1} moves: {path}")
    mouse.run_path(path)
