Micromouse_team
===

Code for a micromouse: a small robot that finds its own way to the middle of a maze. The robot runs CircuitPython on a Raspberry Pi Pico 2 W.

- `src/integrated/` is the code that runs on the robot. **Most work happens here.**
- `src/pico/` has the basic code for each part, and the CircuitPython libraries.
- `src/maze_solver/` is a maze simulator that runs on a computer.
- `src/wifi/` has `boot.py`, which picks the robot's Wi-Fi network when it turns on.
- `.vscode/` has the wireless console, the uploader and the VS Code buttons.
- `hardware/chassis/step/` has the STEP files for the 3D-printed chassis. See [Chassis](#chassis).

**New here?** Follow [Wireless Setup](#wireless-setup) to run the robot. For a brand new Pico, do [System Setup](#system-setup) first.

What Works
----------
| Part | Status |
| --- | --- |
| Motors, left encoder, IMU and distance sensors | Working |
| Wireless console and upload | Working |
| Turning to a heading | Working |
| Driving a set distance, centered between the walls | Working |
| Stopping for a wall ahead | Working |
| Maze solver in the simulator | Working |
| Maze solver on the robot | Working in early tests. Not tested on a full maze yet |
| Chassis | Working. See [Chassis](#chassis) |

Folders
-------

1) src/maze_solver/
	 - Purpose: A text-mode maze simulator and Micromouse-style solver. It models the maze as Cells and Walls and uses a flood-fill (weight propagation) algorithm to compute shortest paths to the finish.
	 - Key modules:
		 - `cell.py` — cell data (address, weight, surrounding walls) and text-print helper.
		 - `wall.py` — wall representation and colorized printing.
		 - `maze.py` — builds maze grid, creates a hard-coded "key" maze layout (size 5 and 16 supported), and contains weight propagation and printing routines.
		 - `mouse.py` — simulated mouse that explores the maze by copying wall information from the maze key into its discovered map, recomputes weights, and chooses next moves.
		 - `main.py` — example runner that creates a maze (16×16 by default), runs the simulation, and prints the result.
	 - How it works: The solver repeatedly updates discovered walls, recomputes cell weights from the finish (flood-fill), and moves to the neighboring cell with the smallest weight (ties prefer the current facing direction). After reaching the finish the simulator runs back to the start to compute a shortest route.
	 - Run (desktop): Install Python 3 and the `colorama` package, then run:

		 ```
		 python src/maze_solver/main.py
		 ```

2) src/pico/
	 - Purpose: the basic code for each part of the robot, for trying one part at a time.
	 - Key modules:
		 - `assembly.py` — sets up every part on the right pins. It can only drive forward and stop.
		 - `motor.py`, `encoder.py`, `imu.py`, `distance_sensor.py` — one file for each kind of part. See [Component Usage](#component-usage).
		 - `code.py` — only sets up the robot. It doesn't drive.
		 - `lib/` — the CircuitPython libraries. The robot needs these for `src/integrated` too.

3) src/integrated/
	 - Purpose: The maze solver and the robot code together. This is what the mouse runs in the maze.
	 - Copies of `src/pico`: the files for each part started as copies, but the ones here do more. If you fix something in one folder, check whether the other needs it too.
	 - Other modules:
		 - `assembly.py` — the whole robot: turning, looking for walls, and starting each drive. The turning numbers are at the top. See [PID Tuning](#pid-tuning).
		 - `forward_move.py` — drives forward down the corridor, with one small function per job. The driving, steering and centering numbers are at the top.
		 - `pid.py` — the PID math. Turning, driving and steering all use it.
		 - `maze.py` — the mouse's map and flood fill, stored as plain numbers so it fits in the Pico's memory.
		 - `mouse.py` — decides where to go. It only talks to the hardware through four `Assembly` methods, listed at the top of the file.
		 - `code.py` — the file the Pico starts. It only has the `DEBUG` switch. `True`: wait for commands from the console. `False`: **drive by itself every time the robot turns on**.
		 - `run.py` — makes the robot, and says what it does in one run. Change this file to try things.
		 - `debug.py` — the console prompt, and loading new code without restarting. You shouldn't need to change it.
	 - Copy it to the Pico: `./transfer.sh /d integrated`. It uses the libraries in `src/pico/lib`, so the Pico needs one plain `./transfer.sh /d` first.

Wireless Setup
----------------
How to run the robot and upload code to it over Wi-Fi from VS Code. The robot's Pico 2 W is already set up, so this is only for your computer. It works on Windows only.

**Once**
1. Install [VS Code](https://code.visualstudio.com/), [Git](https://git-scm.com/) and Python 3 from [python.org](https://www.python.org/downloads/).
2. Get the code:

	```
	git clone https://github.com/WesleyTheFish/Micromouse_team.git
	```
3. In VS Code, click **File > Open Folder** and pick the `Micromouse_team` folder. If it asks whether you trust the authors, click **Yes**.
4. Add the Pico buttons. They are an extension that comes with this repo, not from the VS Code store.
	- Open the Extensions panel (**Ctrl+Shift+X**), click **⋯** at the top, and choose **Install from VSIX...**
	- Pick `.vscode/pico-buttons/pico-buttons.vsix`.
	- **Upload to Pico**, **Ctrl+C** and **Ctrl+D** show up in the bar at the bottom. If they don't, close VS Code and open the folder again.
5. Ask the team for the Pico password. Never put it in this repo.

**Connect to the robot's Wi-Fi**

Your computer and the robot must be on the same network. If the robot doesn't know your network:
1. Plug the Pico in with USB and open `settings.toml` on its drive.
2. Add your network with the next unused number, up to 9. It must be a 2.4 GHz network.

	```
	WIFI_5_NAME = "network name"
	WIFI_5_PASSWORD = "network password"
	```
3. Unplug USB, then turn the robot off and on. `boot.py` (kept in `src/wifi/`) joins the first network on the list that it can see.

**Every time**
1. Turn on the robot, with USB unplugged.
2. Click **Upload to Pico**. The first click only opens the console. Pick `integrated` and type the Pico password. Nothing shows as you type.
3. When it says `Connected`, click **Upload to Pico** again. This saves your files and copies the ones that changed.
4. Wait for `READY`. If it doesn't show up after about 10 seconds, press **Tab**.
5. Put the robot in place and press **Enter**. **It drives right away.**

**Keys in the console**
- **Enter** at `READY`: do one run.
- A command such as `robot.get_walls()`, then **Enter**: run just that. The motors stop when it ends.
- **Ctrl+C**: stop a run. At `READY`, it quits the program instead.
- **Ctrl+D**: restart the program.
- **Ctrl+]**: close the console.

**If it doesn't connect**
- Only one person can be connected at a time. Close other consoles, and any browser tab open on the Pico.
- Check that your computer and the robot are on the same Wi-Fi.
- Without the buttons, use **Terminal > Run Task > Pico wireless console**, and press **F7** to upload.

System Setup
----------------
How to set up a **new** Pico 2 W. You only do this once for each Pico, over USB.

1. Install CircuitPython from [circuitpython.org](https://circuitpython.org/board/raspberry_pi_pico2_w/). The Pico then shows up as a drive called `CIRCUITPY`.
2. Clone this repo, then open a terminal in the `Micromouse_team` folder. On Windows, use Git Bash.
3. Copy the libraries, then the robot code. Replace `/d` with your Pico's drive letter in lowercase. On a Mac, use `/Volumes/CIRCUITPY`.

	```
	./transfer.sh /d
	./transfer.sh /d integrated
	```
4. Copy `src/wifi/boot.py` onto the `CIRCUITPY` drive, next to `code.py`.
5. Make a file called `settings.toml` on the same drive. Choose your own Pico password. **Never put this file in the repo.**

	```
	CIRCUITPY_WEB_API_PASSWORD = "Pico password"
	WIFI_1_NAME = "network name"
	WIFI_1_PASSWORD = "network password"
	```
6. Unplug the Pico and plug it back in, so it joins the Wi-Fi.
7. Find the Pico's name. On the same Wi-Fi, open `http://circuitpython.local` in a browser. The address changes to the Pico's own name, such as `cpy-123abc.local`. Close the tab afterward, because the Pico only allows one connection.
8. Put that name in `DEFAULT_HOST` at the top of `.vscode/pico_console.py`.

Making Changes
----------------
1. Make a branch from an up-to-date `main`. Name it for what it does, such as `feature/move_function`, `fix/...` or `docs/...`.
2. Change the code in this repo, **not** on the Pico's drive.
3. Upload it to the robot and test it. Use Wi-Fi (see [Wireless Setup](#wireless-setup)), or `transfer.sh` over USB.
4. Commit and push your branch.
5. When it works on the robot, open a pull request on GitHub and merge it into `main`.

Component Usage
---------------
With `DEBUG = True`, you can type any of these at the console's `READY` prompt. `robot` is already set up there.

### Pins

| Part | Pins |
| --- | --- |
| Right motor | GP10 and GP9 for direction, GP12 for speed |
| Left motor | GP22 and GP11 for direction, GP8 for speed |
| Right encoder | GP15, GP14 |
| Left encoder | GP0, GP1 |
| IMU | SCL GP26, SDA GP27 |
| Front distance sensor | SCL GP21, SDA GP20 |
| Left distance sensor | SCL GP17, SDA GP16 |
| Right distance sensor | SCL GP3, SDA GP2 |

All three distance sensors use I2C address `0x29`, so each one needs its own pair of pins.

### Whole Robot
- `robot.turn_to_heading_pid(heading)` turns on the spot to face a compass heading, from 0 to 360 degrees. It returns `True` if it got there.
- `robot.reset_heading()` makes the way the mouse faces now the direction it holds. Use it after moving the mouse by hand. The maze solver does this itself when a run starts.
- `robot.move_forward_distance(mm)` drives forward, staying centered between the walls. It holds the heading of the last turn or `reset_heading()`. One maze cell is 180 mm. It stops early for a wall ahead. It returns `True` if it got there, or `False` if a wall was in the way or it ran out of time.
- `robot.get_walls()` looks left, ahead and right. Each answer is `True` (wall), `False` (open) or `None` (can't tell).
- `robot.stop_motors()` stops both motors.

### IMU
A BNO055. It tells the robot which way it is facing.
- `robot.imu.getHeading()` is the direction in degrees, 0 to 360, increasing clockwise. It can be `None` if a reading was missed.
- `robot.imu.get_accurate_heading()` waits until the heading is steady. Use it right after the robot starts.

The other readings are on `robot.imu.sensor`:
- **temperature** - The sensor temperature in degrees Celsius.
- **acceleration** - X, Y, Z acceleration, in meters per second squared.
- **linear_acceleration** - The same, without gravity.
- **gravity** - Only the gravity part, in meters per second squared.
- **magnetic** - X, Y, Z magnetometer values, in microteslas.
- **gyro** - How fast it is turning around X, Y, Z, in radians per second.
- **euler** - Three orientation angles in degrees. The first one is the heading.
- **quaternion** - The orientation as four numbers.

### ToF Sensors
Three VL53L4CX sensors, which measure distance with light: `front_distance`, `left_distance` and `right_distance`.
- `robot.front_distance.get_latest()` is the distance in cm, or `999` if it doesn't see a wall. Run it twice, because the first answer can be from before you moved the mouse.
- `robot.front_distance.see_wall(12)` is `True` if something is closer than 12 cm, `False` if not, and `None` if it can't tell.
- `offset_cm` in `assembly.py` corrects each sensor, because they read a little too far.
- They are in short mode, which reaches about 136 cm.

### DC Motors
Two motors, driven through an L293D motor driver. Power goes up to 65535.
- `robot.motor_left.set_power(power)` runs one motor. Positive is forward and negative is backward.
- `robot.motor_left.stop()` stops it.
- `robot.drive(power, steer)` runs both. Positive steer turns right, and you can leave it out to drive straight. The left motor is weaker, so it always gets 550 more power (`LEFT_EXTRA_POWER` in `assembly.py`).
- At the `READY` prompt the motors stop as soon as a command ends. To see one move, keep the command running: `robot.drive(7000); time.sleep(1)`.
- The same power is weaker on a low battery, so test with a charged one.

### Encoders
They count how far a wheel has turned. **Use the left one.** The right one only has one working signal.
- `robot.left_encoder.position` is the count since the last reset. It goes up when driving forward.
- `robot.left_encoder.distance_mm` is the same in mm.
- `robot.left_encoder.reset()` sets both back to 0.
- One wheel turn is 905 counts, and the wheel is 31.0 mm across. `MM_PER_COUNT` in `encoder.py` turns counts into mm.

PID Tuning
----------
How the mouse was tuned in December 2026, and how to do it again. The first tuning was on a small part of a 3x3 maze, so a full maze may need more. The numbers for turning are at the top of `src/integrated/assembly.py`, and the ones for driving, steering and centering are at the top of `forward_move.py`. `WALL_SEEN_CM` is in `distance_sensor.py`. Each one has a comment.

### The PIDs
A PID turns an error (how far off something is) into motor power. The math is in `pid.py`:
- **P** pushes harder the farther off it is.
- **I** builds up while it stays off, so it can finish the last little bit.
- **D** pushes back against speed, so it brakes before it gets there.

| What | Error | Numbers |
| --- | --- | --- |
| Turning | Degrees left to turn | `PID_...` and `TURN_...` |
| Driving | mm left to go | `DRIVE_...` |
| Steering | Degrees off course | `STEER_...` |

Centering isn't a PID of its own. It measures how far the mouse is from the middle of the corridor and gives steering an angle to lean, 3 degrees for each cm (`CENTER_KP`).

### How to Tune
1. Set `RECORD = True` in `assembly.py` and upload it. The mouse then prints a table after every move.
2. Put the mouse in the start cell with its **wheels** in the middle, not its body.
3. Do two or three runs, and save what the console prints. One run isn't enough, because some problems only show up now and then.
4. Find the cause in the table before changing a number. Most of the problems below weren't caused by the PID numbers.
5. Change one thing, test it, and commit it if it works. Then do the next one.
6. Set `RECORD = False` before committing.

Use a charged battery. The same power is weaker on a low one.

**Reading the drive table**

| Column | Meaning |
| --- | --- |
| `mm_left` | How far it still has to go. Negative means it went too far |
| `speed` | mm per second |
| `left`, `right` | Side wall distances in cm |
| `off_center` | cm from the middle. Positive means too far left |
| `lean` | The angle it is trying to drive at, to get back to the middle |
| `angle` | The angle the IMU says it is at. Positive means right |
| `steer` | Steering power. Positive turns right |
| `i_power` | The power I has built up |
| `output` | Power from the driving PID. Negative means it is going too fast or went too far |

The turn table has `turn_error` (degrees left) and `turn_rate` (degrees per second). `Drove 2.3 degrees crooked, fix is -1.6` comes from the heading fix, number 5 below.

### Problems and Fixes
In the order we found them.

1. **It steered into the wall at openings.** Where a side wall was missing, the sensor saw the end of a wall farther away and centered on that. Now, if the left and right distances add up to more than `BOTH_WALLS_CM`, it only uses the closer wall.

2. **It was off center after every 90 degree turn.** The mouse turns around its wheels, which are 1.7 cm behind the middle of its body. It was stopping with its body in the middle of the cell. Now it stops with its wheels there (`FRONT_CENTER_CM` 5.4 to 3.7). That took it from about 1.7 cm off center after a turn to 0.2 cm.

3. **It sometimes saw a wall that wasn't there, right at the start.** Real walls of the cell read under 7 cm, but false ones had shown up at 10 to 12 cm. We lowered `WALL_SEEN_CM` from 12 to 9. We never recorded a start that failed, so the exact cause isn't certain, but it hasn't happened since.

4. **It swung back and forth at the end of turns.** I kept building up while the mouse was still swinging toward the target, which pushed it past. We lowered `PID_KI` from 800 to 200. Setting it to 0 didn't work in simulation, because some turns never finished.

5. **It drove crooked after some turns.** The IMU said the turn was right, but the mouse was really pointing up to 12 degrees off. The IMU's heading can slip during a fast turn. Turning off its compass didn't help, so we put that back. Now the side walls check the IMU: after each drive, the mouse compares how far sideways it moved by the walls with how far the IMU says it should have moved. If they don't match, it corrects the heading (`HEADING_FIX`). Drives went from 3.3 degrees crooked on average to 0.7.

6. **It swayed while driving.** The left motor is weaker, but the code was giving extra power to the right one, so steering was always fighting a pull to the left. Now the left motor gets the extra power (`LEFT_EXTRA_POWER`), and `STEER_KD` went from 20 to 40 to calm the swings. The average steering error went from 1.5 degrees to 0.9.

7. **It went too far, backed up, then crept forward.** Front sensor readings jump by a few mm. Each one moved the stopping point, and the mouse chased it. Now each reading only moves the stopping point halfway (`FRONT_BLEND`). We also lowered `DRIVE_KI` from 200 to 100, and raised `DRIVE_TOLERANCE` from 2 to 3 mm.

8. **It jittered at the end of every move.** The motors kept flipping between forward and reverse, because the measured speed was noisy. The code read the wheel, then the front sensor, then the time, so the time didn't match the wheel. Now it reads the time together with the wheel, and smooths the speed (`DRIVE_SPEED_BLEND`). If it is too fast but not there yet, it turns the motors off and rolls instead of reversing.

### What Is Left
- 180 degree turns still go about 7 degrees too far before coming back, and sometimes up to 17. 90 degree turns go about 3 degrees too far.
- The IMU can still slip. The heading fix only corrects it after the next drive, so that one drive can end up to 2 cm off center.
- The mouse can't steer while it rolls to a stop with the motors off. This hasn't been a problem on a normal drive.

Chassis
-------
The motors, battery and wheels are held by 3D-printed parts that bolt to the v2 circuit board. The STEP files are in `hardware/chassis/step/`. They open in most CAD programs, and in slicers such as Bambu Studio.

The current parts are on the robot and work well. The battery platform has springs that press on the backs of the three distance sensors to stop them wiggling.

### Printed Parts
Print in PLA, without supports.

| File | Print | Walls | Infill | Layer height | Which way up |
| --- | --- | --- | --- | --- | --- |
| `battery_platform.step` | 1 | 3 | 25% | 0.20 mm | Upside down, flat deck on the bed |
| `motor_mount_right.step` and `motor_mount_left.step` | 1 of each | 4 | 60% | 0.20 mm | Upside down, the face that touches the board on the bed |
| `front_skid.step` | 1 | 4 | 40% | 0.20 mm | On its side |
| `wheel_B_3.25mm_bore.step` | 2 | 4 | 40% | 0.16 mm | Spoked outer face on the bed, hub up |
| `motor_spacer_3.8mm.step` or `motor_spacer_4.0mm.step` | 2 of one kind | 4 | 100% | 0.20 mm | Flat |

- **Wheels:** wheel B, with the bigger 3.25 mm bore, fits our motors best. If it is loose on yours, try `wheel_A_3.15mm_bore.step`, which is tighter. It prints the same way.
- **Motor spacers:** use the thickest pair that still lets the motor mounts sit flat on the board.
- `micromouse_assembly.step` is the whole robot, for checking fits in CAD. The board, motors, battery, screws and O-rings in it are simplified, so don't measure from them.

### Hardware

| Item | Quantity | Where it goes |
| --- | --- | --- |
| M2 x 12 screw | 4 | Through the battery platform and board into the motor mounts |
| M2 x 8 screw | 1 | Front skid |
| M2 nylon washer | 1 | Under the front screw's head |
| O-ring, 25 mm inner diameter x 3 mm thick | 4 | Tires, two on each wheel |
| Battery strap, up to 16 mm wide | 1 | Holds the battery on the platform |

The screws cut their own threads in the plastic, so you don't need nuts. Don't drill the board's holes bigger, because there may be copper close to them. The platform is sized for a 56 x 31 x 14 mm battery.

### Check the Sensor Gaps
You only need this if you build another robot, or if the springs don't press on the sensors. Any version of the battery platform works for this, because its edges haven't moved. Fit it, then measure level with the platform, near the top of each sensor:

| Gap | Should be about |
| --- | --- |
| Side edge of the platform's wide front part to the back of a side sensor | 8.0 to 8.9 mm |
| Front edge of the platform to the back of the front sensor | 13.4 to 14.3 mm |

On the current platform, measure from the flat deck, not from the springs. If a gap is outside its range, the springs need changing.

### Assembly
1. Screw the front skid under the board, with its lip over the front edge. Tighten it gently.
2. Plug in the encoder cables. Put a spacer on each motor, then set the motors in their mounts.
3. Hold the mounts flat under the board. Lower the platform on top, easing each distance sensor outward over its two pads.
4. Put in the four M2 x 12 screws. Tighten them evenly, and stop when they are snug.
5. Put two O-rings on each wheel. Line up the flat side of the shaft and press the wheel on until it is about 0.5 mm from the mount. Hold the motor by its gearbox, not its encoder.
6. Strap the battery down firmly.
7. The springs move the distance sensors slightly, so check their readings again and update `offset_cm` in `assembly.py` if they changed.

The feet behind the wheels stop the robot tipping backward. They sit about 3 mm above the floor, so only the wheels and the front skid should touch it.

Known Issues
------------
- 180 degree turns go a bit too far before coming back, and the IMU sometimes slips in a turn. See [What Is Left](#what-is-left).
- The maze solver hasn't been tested on a full maze yet.
- The right encoder only has one working signal.
- The wireless console only works on Windows.

Next Steps
----------
1. Test the maze solver on a full maze.
2. Tune the 180 degree turns so they don't go too far.

Languages
-----------
- Python: the simulator, and the wireless console
- CircuitPython: the robot
- JavaScript: the VS Code buttons
- Bash: `transfer.sh`

Required Packages
-------
- **Simulator:** `colorama`. Install it with `pip install colorama`.
- **Wireless console:** nothing extra, only Python 3.
- **Robot:** everything is in `src/pico/lib`. The main ones are `adafruit_bno055` (IMU) and `vl53l4cx` (distance sensors). The rest, such as `board` and `pwmio`, are built into CircuitPython.

Authors
---------------
- Wesley Bass (`src/maze_solver`, `src/pico`)
- Miriam Sinton-Remes (`src/pico`)
- Kate Burton (`src/pico`)
- Elizabeth Williams (`src/pico`)
