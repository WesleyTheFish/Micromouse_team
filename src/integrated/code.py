import time

from assembly import Assembly

START = (0, 15)  # bottom left corner
START_DIRECTION = 0  # facing up, away from the bottom wall
FINISH = [(7, 7), (8, 7), (7, 8), (8, 8)]
MAZE_SIZE = 16


def main():
    robot = Assembly()
    print("Driving in 5 seconds, hands off!")
    time.sleep(1)
    start = robot.imu.get_accurate_heading()
    robot.heading = start  # the direction to hold while driving

    # robot.turn_to_heading_pid(start + 90)  # turn right

    while True:
        print(robot.imu.getHeading())
    print(robot.move_forward_distance(2000, timeout=10))  # 3 cells
    time.sleep(0.5)
    print("Degrees off course:", robot.heading_error(start))

    # try:
    #     solver = mouse.Mouse(robot, START, START_DIRECTION, FINISH, MAZE_SIZE)
    #     path = solver.solve_maze()
    #     if path is None:
    #         print("Stopped before finishing")
    #         return
    #     print("Best path is", len(path) - 1, "moves:", path)
    #     solver.run_path(path)
    # finally:
    #     robot.stop_motors()  # runs even if something above crashes


if __name__ == "__main__":
    main()
