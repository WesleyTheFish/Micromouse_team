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

    def move_forward(self, speed=65000):
        if self.side == "right":
            dir = self.CLOCKWISE
        else:
            dir = self.COUNTERCLOCKWISE
        self.motor_a.value, self.motor_b.value = dir
        self.enable_pin.duty_cycle = speed
        # print(f"Motor moving forward with speed: {speed}")

    def move_backward(self, speed=65000):
        if self.side == "right":
            dir = self.COUNTERCLOCKWISE
        else:
            dir = self.CLOCKWISE
        self.motor_a.value, self.motor_b.value = dir
        self.enable_pin.duty_cycle = speed

    def stop(self):
        self.enable_pin.duty_cycle = 0
