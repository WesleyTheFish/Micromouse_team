"""The mouse's map of the maze, plus the flood fill that works out the route.

Same idea as maze_solver/maze.py, but it stores plain numbers instead of Wall and
Cell objects so that it fits in the Pico's memory.

Cells are (x, y). (0, 0) is the top left, x goes right and y goes down.
Directions are degrees clockwise, like the IMU: 0 = up, 90 = right, 180 = down, 270 = left.
"""

from array import array

# Checked in this order, the same as maze_solver, so both make the same choices on a tie
DIRECTIONS = (270, 90, 0, 180)
DIRECTION_NAMES = {0: "UP", 90: "RIGHT", 180: "DOWN", 270: "LEFT"}

# How x and y change when you move one cell in each direction
STEP = {0: (0, -1), 90: (1, 0), 180: (0, 1), 270: (-1, 0)}

# Each cell's four walls are stored in one number: add up the values of the walls it has
WALL_VALUE = {0: 1, 90: 2, 180: 4, 270: 8}


class Maze:
    def __init__(self, finish, size=16):
        self.size = size
        self.finish = finish
        self.unreachable = size**2 + 1
        self.walls = bytearray(size * size)
        self.weights = array("H", [self.unreachable] * (size * size))

    def _index(self, cell):
        """where a cell is stored in the walls and weights lists"""
        return cell[1] * self.size + cell[0]

    def neighbor(self, cell, direction):
        """the next cell in that direction, or None if that is outside the maze"""
        x = cell[0] + STEP[direction][0]
        y = cell[1] + STEP[direction][1]
        if 0 <= x < self.size and 0 <= y < self.size:
            return (x, y)
        return None

    def has_wall(self, cell, direction):
        if self.neighbor(cell, direction) is None:
            return True  # the outer walls are always there
        return bool(self.walls[self._index(cell)] & WALL_VALUE[direction])

    def set_wall(self, cell, direction, blocked):
        """records a wall (or an opening) on both of the cells that share it"""
        other = self.neighbor(cell, direction)
        if other is None:
            return  # never let a bad reading open an outer wall
        for address, side in ((cell, direction), (other, (direction + 180) % 360)):
            if blocked:
                self.walls[self._index(address)] |= WALL_VALUE[side]
            else:
                self.walls[self._index(address)] &= ~WALL_VALUE[side]

    def forget_walls(self):
        for i in range(len(self.walls)):
            self.walls[i] = 0

    def weight(self, cell):
        """number of steps from this cell to the finish"""
        return self.weights[self._index(cell)]

    def update_weights(self):
        """updates all weights of the maze, spreading outward from the finish"""
        for i in range(len(self.weights)):
            self.weights[i] = self.unreachable
        for cell in self.finish:
            self.weights[self._index(cell)] = 0

        queue = list(self.finish)  # cells to visit, starting at the finish
        i = 0
        while i < len(queue):
            cell = queue[i]
            i += 1
            new_weight = self.weight(cell) + 1
            for direction in DIRECTIONS:
                if self.has_wall(cell, direction):
                    continue
                other = self.neighbor(cell, direction)
                if self.weight(other) > new_weight:
                    self.weights[self._index(other)] = new_weight
                    queue.append(other)

    def print_maze(self, position, direction):
        """prints the walls found so far, each cell's weight, and the mouse as an arrow"""
        arrow = {0: "^", 90: ">", 180: "v", 270: "<"}[direction]
        for y in range(self.size):
            top = ""
            middle = ""
            for x in range(self.size):
                cell = (x, y)
                top += "+---" if self.has_wall(cell, 0) else "+   "
                middle += "|" if self.has_wall(cell, 270) else " "
                if cell == position:
                    middle += " " + arrow + " "
                elif self.weight(cell) == self.unreachable:
                    middle += " ? "
                else:
                    middle += "{:3d}".format(self.weight(cell))
            print(top + "+")
            print(middle + "|")
        print("+---" * self.size + "+")
