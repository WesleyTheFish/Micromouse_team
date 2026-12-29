Micromouse_team
===

This repository contains a Micromouse project with three main parts:

- A desktop Python maze simulator and solver (under `src/maze_solver/`).
- Prototype CircuitPython code to communicate with different sensors on a Pico-based robot (under `src/pico/`).
- The maze solver running on the robot (under `src/integrated/`).

Summary
-------

This README briefly describes what each folder does, how to run the simulator, known issues in the hardware code, and suggested next steps.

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
	 - Purpose: CircuitPython code that implements a small `Assembly` class that composes motors, encoders, ToF distance sensors, and an IMU for a Pico robot.
	 - Key modules:
		 - `assembly.py` — high-level assembly combining `Motor`, `Encoder`, and `IMU` objects and providing simple motion methods (forward/back/turn).
		 - `motor.py` — simple motor wrapper using `digitalio` for direction and `pwmio.PWMOut` for speed control.
		 - `encoder.py` — intended quadrature encoder reader.
		 - `imu.py` — wrapper around an Adafruit BNO055 driver.
		 - `distance_sensor.py`, `oled.py` — Not implemented yet.
		 - `code.py` — a short demo script that instantiates `Assembly` and runs a brief forward/back motion.
	 - Notes: This code targets CircuitPython on a Pico and depends on Adafruit libraries (e.g., `adafruit_bno055`, `adafruit_vl53l1x`, `adafruit_displayio_ssd1306`). It is prototype-level and requires small fixes to run on hardware.

3) src/integrated/
	 - Purpose: The maze solver and the robot code together. This is what the mouse runs in the maze.
	 - Copies of `src/pico`: `encoder.py`, `imu.py` and `motor.py` are the same. `assembly.py` and `distance_sensor.py` also have what the solver needs. A fix in one folder needs copying to the other.
	 - Other modules:
		 - `maze.py` — the mouse's map and flood fill, stored as plain numbers so it fits in the Pico's memory.
		 - `mouse.py` — decides where to go. It only talks to the hardware through four `Assembly` methods, listed at the top of the file.
		 - `code.py` — the file the Pico starts. It only has the `DEBUG` switch. `True`: wait for commands from the console. `False`: **drive by itself every time the robot turns on**.
		 - `run.py` — what the robot does in one run. Change this file to try things.
		 - `debug.py` — the console prompt, and loading new code without restarting. You shouldn't need to change it.
	 - Copy it to the Pico: `./transfer.sh /d integrated`. It uses the libraries in `src/pico/lib`, so the Pico needs one plain `./transfer.sh /d` first.
	 - Test the solver on a computer: `python tests/test_pico_solver.py` (needs `colorama`).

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
1. Install CircuitPython on a Pico using: https://circuitpython.org/board/raspberry_pi_pico/ 
2. Clone this repo on a laptop.
3. depending on your OS, you need to open a specific type of terminal.
	- Windows: Open Git Bash.
	- macOS/Linux: Open Standard Terminal.
4. Run shell script: "./transfer.sh /d". 
	- The first argument accesses the shell script, make sure that the shell script is in the root folder where the terminal is located. 
	- The second argument "/d", is the letter of the drive the board shows up as when plugged in. If it is a different letter, change the argument accordingly. The drive should show up as "CIRCUITPY (E:)". The letter in the script should be lowercase.

Making Changes
----------------
1. When testing, make all changes in the repo, NOT the pico drive. When you want to test the changes, upload it over Wi-Fi (see Wireless Setup) or run the shell script to transfer the updated code to the pico drive.
2. When done, commit and push changes to the repo.

## Component Usage

### IMU 
- Accessible Fields
	- **temperature** - The sensor temperature in degrees Celsius.
	- **acceleration** - This is a 3-tuple of X, Y, Z axis accelerometer values in meters per second squared.
	- **magnetic** - This is a 3-tuple of X, Y, Z axis magnetometer values in microteslas.
	- **gyro** - This is a 3-tuple of X, Y, Z axis gyroscope values in degrees per second.
	- **euler** - This is a 3-tuple of orientation Euler angle values.
	- **quaternion** - This is a 4-tuple of orientation quaternion values.
	- **linear_acceleration** - This is a 3-tuple of X, Y, Z linear acceleration values (i.e. without effect of gravity) in meters per second squared.
	- **gravity** - This is a 3-tuple of X, Y, Z gravity acceleration values (i.e. without the effect of linear acceleration) in meters per second squared.

### ToF Sensor

### OLED Display

### DC Motors

### Encoders


Known issues (pico code)
------------------------
- Live async encoder reading needs to be implemented

Languages
-----------
- Python
- Circuit Python
- Markdown

Required Packages
-------
| Desktop / Standard    | CircuitPython / Hardware  |
|           ---         |           ---             |
|        Colorama       |         digitalio         |
|                       |          pwmio            |
|                       |          board            |
|                       |          asyncio          |
|                       |          time             |
|                       | adafruit_vl53l1x (ToF sensor) |
|                       |    adafruit_bno055 (IMU)  |




	


Authors
---------------
- Wesley Bass (`src/maze_solver`, `src/pico`)
- Miriam Sinton-Remes (`src/pico`)
- Kate Burton (`src/pico`)
- Elizabeth Williams (`src/pico`)