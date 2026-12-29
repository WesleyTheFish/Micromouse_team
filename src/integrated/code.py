"""The Pico starts this file. What the robot does in a run is in run.py."""

DEBUG = True  # True: wait for commands from the console. False: drive at power-up

if DEBUG:
    import debug

    debug.start()
else:
    from assembly import Assembly
    from run import run

    run(Assembly())
