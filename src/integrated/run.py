"""What the robot does in one run. Change this file to try things."""


def run(robot):
    robot.heading = robot.imu.get_accurate_heading()  # waits until the IMU is steady

    print("Got there:", robot.move_forward_distance(360))

    # To solve the maze instead:
    # START = (0, 15)  # bottom left corner
    # START_DIRECTION = 0  # facing up, away from the bottom wall
    # FINISH = [(7, 7), (8, 7), (7, 8), (8, 8)]
    # MAZE_SIZE = 16
    # solver = mouse.Mouse(robot, START, START_DIRECTION, FINISH, MAZE_SIZE)
    # path = solver.solve_maze()
    # if path is None:
    #     print("Stopped before finishing")
    #     return
    # print(f"Best path is {len(path) - 1} moves: {path}")
    # solver.run_path(path)
