import time

import mouse

# True:  you carry the mouse and it tells you where to go. The motors stay off.
# False: the mouse drives itself. Needs turn_to_heading and move_forward_distance.
HAND_CARRIED = True

START = (0, 15)  # bottom left corner
START_DIRECTION = 0  # facing up, away from the bottom wall
FINISH = [(7, 7), (8, 7), (7, 8), (8, 8)]
MAZE_SIZE = 16


def main():
    if HAND_CARRIED:
        from hand_carried import HandCarried

        robot = HandCarried()
        input("Put the mouse in the start cell, facing up, then press Enter: ")
    else:
        from assembly import Assembly

        robot = Assembly()
        print("Driving in 5 seconds, hands off!")
        time.sleep(5)

    try:
        solver = mouse.Mouse(robot, START, START_DIRECTION, FINISH, MAZE_SIZE)
        path = solver.solve_maze()
        if path is None:
            print("Stopped before finishing")
            return
        print("Best path is", len(path) - 1, "moves:", path)
        solver.run_path(path)
    finally:
        robot.stop_motors()  # runs even if something above crashes


if __name__ == "__main__":
    main()
