"""Debug mode: a prompt that runs the robot and loads new code without restarting the Pico.

You shouldn't need to change this file. What the robot does is in run.py.
A change to this file or code.py needs a restart. Upload does that by itself."""

import gc
import os
import sys
import time
import traceback

import supervisor  # type: ignore

# The console (.vscode/pico_console.py) sends these keys
UPLOAD_KEY = "\x15"  # it wants to copy new files
LOAD_KEY = "\x0c"  # it is done copying
RESTART_KEY = "\x04"  # Ctrl+D
SPECIAL_KEYS = (UPLOAD_KEY, LOAD_KEY, RESTART_KEY)


def start():
    keep_wifi_awake()
    names = start_robot()
    while True:
        command = read_command(ready=names is not None)
        if command == RESTART_KEY:
            supervisor.reload()
        elif command == UPLOAD_KEY:
            supervisor.runtime.autoreload = False  # don't restart after every file
            print("\nWaiting for new files")
        elif command == LOAD_KEY:
            names = load_new_files(names)
        elif names is not None:
            do_command(command or "run(robot)", names)


def start_robot(after_load=False):
    """Returns the names you can use at the prompt, or None if the files have a mistake."""
    try:
        from assembly import Assembly
        from run import run

        return {"robot": Assembly(), "run": run, "time": time}
    except Exception as error:  # noqa: BLE001 - show any mistake, don't quit
        if after_load and ("in use" in str(error) or isinstance(error, MemoryError)):
            restart(error)  # only a restart frees everything
        show(error)
        return None


def do_command(command, names):
    """Runs one line of Python. Ctrl+C stops it, and the motors always stop at the end."""
    try:
        try:
            result = eval(command, names)
        except SyntaxError:  # not a value, so something like x = 5
            result = exec(command, names)  # noqa: S102 - running typed code is the point
        if result is not None:
            print(result)
    except KeyboardInterrupt:
        print("Stopped with Ctrl+C")
    except Exception as error:  # noqa: BLE001 - show any mistake, don't quit
        show(error)
    finally:
        names["robot"].stop_motors()


# --- The prompt ---


def show_prompt(ready):
    if ready:
        print("\nREADY: press Enter to run, or type a command")
    else:
        print("\nNOT READY: fix the mistake above and upload again")
    print("> ", end="")


def read_command(ready):
    """Waits for a typed line, or one of the special keys."""
    forget_keys()  # pressed during the last command
    show_prompt(ready)
    line = ""
    connected = True
    while True:
        if not supervisor.runtime.serial_bytes_available:
            was_connected = connected
            connected = supervisor.runtime.serial_connected
            if connected and not was_connected:
                line = ""
                show_prompt(ready)  # the console missed it while it was away
            time.sleep(0.005)
            continue
        key = sys.stdin.read(1)
        if key in SPECIAL_KEYS:
            return key
        if key in ("\r", "\n"):  # Enter
            print()
            return line.strip()
        if key in ("\b", "\x7f"):  # Backspace
            if line:
                line = line[:-1]
                print("\b \b", end="")
        elif key == "\t":
            line = ""
            show_prompt(ready)
        elif key == "\x1b":  # an arrow key, which is a few characters long
            time.sleep(0.02)
            forget_keys()
        elif key >= " ":
            line += key
            print(key, end="")


def forget_keys():
    while supervisor.runtime.serial_bytes_available:
        sys.stdin.read(1)


def show(error):
    print("".join(traceback.format_exception(error)))


# --- Loading new code ---


def load_new_files(names):
    """Swaps in the uploaded files without restarting. Returns the same as start_robot."""
    print("\nLoading the new code")
    try:
        if names is not None:
            names["robot"].stop_motors()
            free_pins(names["robot"], set())
            names.clear()
        for name in os.listdir("/"):  # makes Python read the robot's files again
            if name.endswith(".py") and name not in ("code.py", "debug.py"):
                sys.modules.pop(name[:-3], None)
        gc.collect()
    except Exception as error:  # noqa: BLE001 - a restart fixes any of them
        restart(error)
    supervisor.runtime.autoreload = True
    return start_robot(after_load=True)


def free_pins(thing, seen):
    """Lets go of every pin used by `thing` or anything inside it, so new code can use them."""
    if id(thing) in seen:
        return
    seen.add(id(thing))
    for part in list(getattr(thing, "__dict__", {}).values()):
        free_pins(part, seen)
    if hasattr(thing, "deinit"):
        thing.deinit()


def restart(reason):
    print("Restarting instead:", repr(reason))
    time.sleep(1)  # so the console gets the reason before the connection drops
    supervisor.reload()


def keep_wifi_awake():
    """Makes the wireless console less likely to drop."""
    try:
        import cyw43  # type: ignore

        cyw43.set_power_management(cyw43.PM_DISABLED)
    except ImportError:
        pass  # the old Pico has no Wi-Fi
