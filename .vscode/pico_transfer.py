"""transfer.sh, but over Wi-Fi. Copies src/<folder> to the Pico.

Start it with Terminal > Run Task > "Pico wireless transfer", or:
    python .vscode/pico_transfer.py [pico or integrated] [address]

It stops the running program first and leaves it stopped, so the robot can't drive off with
half of the new files. To run the new code: open the wireless console and press Ctrl+D.
Files that haven't changed are skipped. The Pico must not be plugged into a computer by USB,
and the wireless console must be closed, because the Pico allows one connection at a time.
"""

import base64
import getpass
import http.client
import os
import sys
import time
import urllib.parse

from pico_console import DEFAULT_HOST, PicoSocket, WrongPassword

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
SKIP_FOLDERS = ("__pycache__",)
TRIES = 4  # the Pico sometimes drops a connection while it is busy


class TransferError(Exception):
    pass


class NothingCopied(TransferError):
    """It failed before changing any file"""


def find_files(folder):
    """(folders, files) inside `folder`, as paths with / like the Pico uses. code.py is last"""
    folders, files = [], []
    for path, names, file_names in os.walk(folder):
        names[:] = sorted(n for n in names if n not in SKIP_FOLDERS and not n.startswith("."))
        inside = os.path.relpath(path, folder).replace("\\", "/")
        prefix = "" if inside == "." else inside + "/"
        if prefix:
            folders.append(prefix)
        files += [prefix + n for n in sorted(file_names) if not n.startswith(".")]
    files.sort(key=lambda name: name == "code.py")
    return folders, files


def pause_program(host, password, port=80, timeout=40):
    """stops code.py and waits for the >>> prompt, where saving files can't start it again.

    The Pico closes the connection when its program stops, so losing it here is normal: connect
    again and carry on. Never send Enter here, because that starts a run in code.py."""
    end = time.monotonic() + timeout
    problem = "no answer"
    connected = False
    keys = "\x03"  # Ctrl+C stops a run, the program, or a half typed line
    while time.monotonic() < end:
        try:
            pico = PicoSocket(host, password, port)
        except OSError as error:
            problem = error
            time.sleep(1)
            continue
        connected = True
        try:
            pico.sock.settimeout(1)
            seen = b""
            while time.monotonic() < end:
                pico.send(keys)
                # A space opens the prompt once the program has stopped, and code.py ignores it
                keys = " " if keys == "\x03" else "\x03"
                quiet_at = time.monotonic() + 1
                while time.monotonic() < quiet_at:
                    try:
                        seen += pico.receive()
                    except TimeoutError:
                        break
                    if seen.rstrip().endswith(b">>>"):
                        return
        except OSError as error:
            problem = error
        finally:
            pico.close()
        time.sleep(0.5)
    if connected:
        raise NothingCopied(f"Couldn't stop the running program ({problem}), so nothing was copied.")
    raise NothingCopied(
        f"Can't connect to the Pico ({problem}), so nothing was copied. Check that it is on, that "
        "this computer is on the same Wi-Fi, and that other consoles and browser tabs are closed.")


class Files:
    """reads and writes the Pico's files"""

    def __init__(self, host, password, port=80):
        self.host, self.port = host, port
        self.login = "Basic " + base64.b64encode((":" + password).encode()).decode()

    def request(self, method, path, body=None):
        """(status, data) for one request. The Pico only handles one at a time"""
        headers = {"Authorization": self.login, "Connection": "close"}
        if method == "PUT":
            headers["X-Timestamp"] = str(int(time.time() * 1000))
        for attempt in range(TRIES):
            connection = http.client.HTTPConnection(self.host, self.port, timeout=10)
            try:
                connection.request(method, "/fs/" + urllib.parse.quote(path), body, headers)
                answer = connection.getresponse()
                return answer.status, answer.read()
            except (OSError, http.client.HTTPException) as error:
                problem = error
                time.sleep(1 + attempt)
            finally:
                connection.close()
        raise TransferError(f"Lost the Pico at {path or 'the start'} ({problem!r}).")

    def write(self, path, body):
        status, _ = self.request("PUT", path, body)
        if status == 409:
            raise TransferError("The Pico won't accept files while it is plugged into a computer "
                                "by USB. Unplug it (or use transfer.sh) and try again.")
        if status == 413:
            raise TransferError(f"There isn't enough space on the Pico for {path}.")
        if status not in (201, 204):
            raise TransferError(f"The Pico refused {path} (error {status}).")

    def read(self, path):
        status, data = self.request("GET", path)
        return data if status == 200 else None


def transfer(folder, host, password, port=80, stop=True):
    """Copies the changed files and returns their names. stop=False is only for when code.py
    has said it is waiting for new files"""
    folders, names = find_files(folder)
    if stop:
        print("Stopping the program on the Pico...")
        pause_program(host, password, port)
        time.sleep(0.5)
    pico = Files(host, password, port)
    for name in folders:
        pico.write(name, b"")
    copied = []
    for name in names:
        with open(os.path.join(folder, name), "rb") as file:
            data = file.read()
        if pico.read(name) == data:
            continue
        print("  " + name)
        pico.write(name, data)
        if pico.read(name) != data:
            raise TransferError(f"{name} didn't arrive correctly.")
        copied.append(name)
    print(f"Done: {len(copied)} copied and checked, {len(names) - len(copied)} already up to date.")
    return copied


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "pico"  # the same default as transfer.sh
    host = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_HOST
    folder = os.path.join(SRC, name)
    if not os.path.isdir(folder):
        sys.exit(f"Error: '{folder}' does not exist.")
    print(f"Copying src/{name} to {host}")
    print("Password = CIRCUITPY_WEB_API_PASSWORD in the Pico's settings.toml, not the Wi-Fi one.")
    password = getpass.getpass("Pico password (nothing shows as you type): ")
    try:
        transfer(folder, host, password)
        print("The program is still stopped. To run it, open the wireless console and press Ctrl+D.")
    except WrongPassword:
        sys.exit("The Pico didn't accept that password. Nothing was copied.")
    except NothingCopied as error:
        sys.exit(f"Error: {error}")
    except TransferError as error:
        sys.exit(f"Error: {error}\nIf some files were already copied, run this again before driving.")


if __name__ == "__main__":
    main()
