import digitalio  # type: ignore
import pwmio  # type: ignore


class Motor:
    def __init__(self, side, port_a, port_b, enable_pin):

        # determines direction of motor by setting the values of the two pins
        self.motor_a = digitalio.DigitalInOut(port_a)
        self.motor_a.direction = digitalio.Direction.OUTPUT

        self.motor_b = digitalio.DigitalInOut(port_b)
        self.motor_b.direction = digitalio.Direction.OUTPUT

        # Sets Speed of motor using PWM on the enable pin
        self.enable_pin = pwmio.PWMOut(enable_pin)

        # Initialize duty cycle to 0
        self.enable_pin.duty_cycle = 0

        self.side = side

        self.CLOCKWISE = (False, True)
        self.COUNTERCLOCKWISE = (True, False)

    def set_power(self, power):
        """Spins the wheel. Positive = forward, negative = backward, up to 65535."""
        # The motors face opposite ways, so forward is clockwise on the right only
        if (power > 0) == (self.side == "right"):
            self.motor_a.value, self.motor_b.value = self.CLOCKWISE
        else:
            self.motor_a.value, self.motor_b.value = self.COUNTERCLOCKWISE
        self.enable_pin.duty_cycle = abs(power)

    def stop(self):
        self.enable_pin.duty_cycle = 0
