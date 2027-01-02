"""Turns "how far off am I?" into motor power. Turning, driving and steering all use it."""


class PID:
    def __init__(self, kp, ki, kd, i_max, i_zone=None):
        """i_max is the most power I may add. With an i_zone, I only builds up when the
        error is smaller than that, and starts again when the error crosses 0."""
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.i_max = i_max
        self.i_zone = i_zone
        self.reset()

    def reset(self):
        """Forgets the power I has built up."""
        self.i_power = 0
        self.last_error = 0

    def update(self, error, speed, dt):
        """Returns the power to use. speed is how fast it is moving toward the target, and
        dt is the seconds since the last update."""
        if self.i_zone is not None and error * self.last_error < 0:
            self.i_power = 0  # it crossed the target, so start I again
        self.last_error = error

        # I: the longer it is off, the harder it pushes
        if self.i_zone is None or abs(error) < self.i_zone:
            self.i_power += error * self.ki * dt
            self.i_power = max(-self.i_max, min(self.i_max, self.i_power))

        return error * self.kp + self.i_power - speed * self.kd  # P + I + D
