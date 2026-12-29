"""Wireless console and uploader for the Pico 2 W. Runs in the VS Code terminal.

Start it with Terminal > Run Task > "Pico wireless console", or:
    python .vscode/pico_console.py [folder in src] [address]

With DEBUG = True in code.py, Enter starts a run once the Pico says READY.
F7 copies the files that changed in src/<folder> to the Pico. At READY, the Pico keeps running
and just loads the new files. Otherwise its program is stopped first and restarted afterward,
unless DEBUG is off in the new code.py. Then it is left stopped, because it would drive.
Ctrl+C stops a run, or the program if nothing is running. Ctrl+D restarts code.py.
Ctrl+] closes this console. The status bar buttons in VS Code (pico-buttons) press these same
keys. The Pico allows one connection at a time, so close any browser tab that is open on it.
"""

import base64
import ctypes
import msvcrt
import os
import re
import socket
import struct
import sys
import threading
import time

DEFAULT_HOST = "cpy-edd4fd.local"  # this Pico's own name, the same on every network
QUIT_KEY = "\x1d"  # Ctrl+]
RESTART_KEY = "\x04"  # Ctrl+D
GET_READY_KEY = "\x15"  # these two are UPLOAD_KEY and LOAD_KEY in src/integrated/debug.py
LOAD_KEY = "\x0c"
GOT_READY = b"Waiting for new files"  # what debug.py answers
UPLOAD_KEY = "<upload>"  # stands for F7, never sent to the Pico
ARROWS = {"H": "\x1b[A", "P": "\x1b[B", "M": "\x1b[C", "K": "\x1b[D",
          "G": "\x1b[H", "O": "\x1b[F", "S": "\x1b[3~", "A": UPLOAD_KEY}


class WrongPassword(Exception):
    pass


class PicoSocket:
    """The Pico's web serial connection (a small WebSocket client)"""

    def __init__(self, host, password, port=80):
        info = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        self.address = info[0][4][0]
        self.sock = socket.create_connection(info[0][4], timeout=6)
        self.lock = threading.Lock()
        self.buffer = b""
        try:
            self._handshake(host, password)
            self.sock.settimeout(None)
            # Give up after about 25 seconds of silence. A shorter gap in the Wi-Fi is fine:
            # what the Pico printed meanwhile still arrives
            self.sock.ioctl(socket.SIO_KEEPALIVE_VALS, (1, 5000, 2000))
        except BaseException:
            self.sock.close()
            raise

    def _handshake(self, host, password):
        login = base64.b64encode((":" + password).encode()).decode()
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((
            "GET /cp/serial/ HTTP/1.1\r\n"
            f"Host: {host}\r\n"
            f"Authorization: Basic {login}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            "Sec-WebSocket-Version: 13\r\n"
            f"Sec-WebSocket-Key: {key}\r\n\r\n").encode())
        while b"\r\n\r\n" not in self.buffer:
            data = self.sock.recv(1024)
            if not data:
                raise ConnectionError("the Pico closed the connection")
            self.buffer += data
        head, self.buffer = self.buffer.split(b"\r\n\r\n", 1)
        status = head.split(b"\r\n")[0].decode(errors="replace")
        code = status.split(" ")[1] if " " in status else ""
        if code == "401":
            raise WrongPassword
        if code != "101":
            raise ConnectionError("unexpected answer: " + status)

    def _read(self, count):
        while len(self.buffer) < count:
            data = self.sock.recv(4096)
            if not data:
                raise ConnectionError("the Pico closed the connection")
            self.buffer += data
        data, self.buffer = self.buffer[:count], self.buffer[count:]
        return data

    def receive(self):
        """the next piece of serial output, as bytes"""
        while True:
            first, second = self._read(2)
            length = second & 0x7F
            if length == 126:
                length = struct.unpack(">H", self._read(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._read(8))[0]
            mask = self._read(4) if second & 0x80 else None
            data = self._read(length)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            kind = first & 0x0F
            if kind in (0, 1, 2):
                return data
            if kind == 8:
                raise ConnectionError("the Pico closed the connection")
            if kind == 9:
                self._send(10, data)

    def send(self, text):
        data = text.encode()
        for i in range(0, len(data), 64):  # small pieces, so a paste doesn't overflow the Pico
            self._send(1, data[i:i + 64])

    def _send(self, kind, data):
        mask = os.urandom(4)
        body = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        with self.lock:
            self.sock.sendall(bytes([0x80 | kind, 0x80 | len(data)]) + mask + body)

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()


def set_up_terminal():
    """lets Ctrl+C reach the Pico instead of stopping this program, and turns on colors"""
    kernel = ctypes.windll.kernel32
    kernel.GetStdHandle.restype = ctypes.c_void_p
    mode = ctypes.c_uint32()
    for handle_id, clear, add in ((-10, 0x0001, 0), (-11, 0, 0x0004)):
        handle = ctypes.c_void_p(kernel.GetStdHandle(handle_id))
        if kernel.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel.SetConsoleMode(handle, (mode.value & ~clear) | add)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def read_keys():
    """waits for a key, and returns it with anything else already typed or pasted"""
    keys = ""
    while True:
        key = msvcrt.getwch()
        if key in ("\x00", "\xe0"):
            key = ARROWS.get(msvcrt.getwch(), "")
        keys += key
        if not msvcrt.kbhit():
            return keys


def ask_password():
    """like getpass, but a button pressed too early doesn't end up in the password"""
    print("Pico password (nothing shows as you type): ", end="", flush=True)
    password = ""
    while True:
        key = msvcrt.getwch()
        if key in ("\x00", "\xe0"):
            msvcrt.getwch()  # an arrow or F key
        elif key in ("\r", "\n"):
            print()
            return password
        elif key == "\x03":
            raise KeyboardInterrupt
        elif key == "\b":
            password = password[:-1]
        elif key >= " ":
            password += key


def waits_for_key(folder):
    """True if code.py in this folder has DEBUG on, so it waits before it drives"""
    try:
        with open(os.path.join(folder, "code.py"), encoding="utf-8") as file:
            return bool(re.search(r"^DEBUG\s*=\s*True\b", file.read(), re.MULTILINE))
    except OSError:
        return False


class Console:
    def __init__(self, folder):
        self.folder = folder  # what F7 copies
        self.upload_wanted = False
        self.still_running = False  # True if code.py is waiting for the upload
        self.key_after = None  # pressed as soon as it is connected again
        self.pico = None  # None while disconnected
        self.done = False

    def keyboard(self):
        while not self.done:
            keys = read_keys()
            if QUIT_KEY in keys:
                self.done = True
                if self.pico:
                    self.pico.close()
                return
            pico = self.pico
            if UPLOAD_KEY in keys:
                if self.upload_wanted:
                    continue
                self.still_running = False
                self.upload_wanted = True
                if pico:
                    # The upload needs the Pico's only connection. Give code.py a moment to say
                    # it can keep running, and if it doesn't answer, stop it the usual way
                    timer = threading.Timer(2, pico.close)
                    timer.daemon = True
                    timer.start()
                    try:
                        pico.send(GET_READY_KEY)
                    except OSError:
                        pass
                continue
            if pico and keys:
                try:
                    pico.send(keys)
                except OSError:
                    pass  # the main loop notices and reconnects

    def upload(self, host, password, port):
        """copies the changed files. The console is disconnected while this runs"""
        print(f"\n[Uploading src/{os.path.basename(self.folder)}]")
        keep_running = self.still_running and waits_for_key(self.folder)
        try:
            copied = pico_transfer.transfer(
                self.folder, host, password, port, stop=not keep_running)
            if keep_running and not {"code.py", "debug.py"} & set(copied):
                self.key_after = LOAD_KEY  # also turns auto-reload back on if nothing changed
                print("[Upload done, loading the new code]")
            elif waits_for_key(self.folder):
                self.key_after = RESTART_KEY
                print("[Upload done, starting the new code. It won't drive until you press Enter]")
            else:
                print("[Upload done. DEBUG is off, so the program is stopped. Ctrl+D or turning the "
                      "Pico off and on runs it, AND THE ROBOT DRIVES]")
        except pico_transfer.WrongPassword:
            print("[Upload failed: the Pico didn't accept that password]")
        except pico_transfer.NothingCopied as error:
            print(f"[Upload failed: {error}]")
        except (pico_transfer.TransferError, OSError) as error:
            print(f"[Upload failed: {error}]")
            print("[Some files may be new and some old, so upload again before driving]")
        self.upload_wanted = False  # also forgets extra presses made during the upload

    def run(self, host, password, port=80):
        threading.Thread(target=self.keyboard, daemon=True).start()
        last_problem = None
        while not self.done:
            if self.upload_wanted:
                self.upload(host, password, port)
                continue
            try:
                pico = PicoSocket(host, password, port)
            except OSError as error:
                problem = ("can't find it on this network" if isinstance(error, socket.gaierror)
                           else str(error))
                if problem != last_problem:
                    print(f"[Not connected: {problem}. Is a browser tab open on the Pico, or is "
                          "it on another Wi-Fi network? Still trying, Ctrl+] to quit]")
                    last_problem = problem
                time.sleep(2)
                continue
            last_problem = None
            self.pico = pico
            if self.done or self.upload_wanted:  # pressed while it was connecting
                self.pico = None
                pico.close()
                continue
            print(f"[{time.strftime('%H:%M:%S')} Connected to {host} ({pico.address}). F7 uploads, Ctrl+C stops, "
                  "Ctrl+D restarts, Ctrl+] quits]")
            try:
                if self.key_after:
                    pico.send(self.key_after)
                    self.key_after = None
                recent = b""
                while True:
                    data = pico.receive()
                    sys.stdout.buffer.write(data)
                    sys.stdout.buffer.flush()
                    recent = (recent + data)[-200:]
                    if self.upload_wanted and GOT_READY in recent:
                        self.still_running = True
                        break
            except OSError as error:
                if not (self.done or self.upload_wanted):
                    print(f"\n[{time.strftime('%H:%M:%S')} Connection lost, reconnecting: {error}]")
            finally:
                self.pico = None
                pico.close()
            if not (self.done or self.upload_wanted):
                time.sleep(1)
        print("\n[Console closed]")


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "integrated"
    host = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_HOST
    folder = os.path.join(pico_transfer.SRC, name)
    if not os.path.isdir(folder):
        sys.exit(f"Error: '{folder}' does not exist.")
    print("Password = CIRCUITPY_WEB_API_PASSWORD in the Pico's settings.toml, not the Wi-Fi one.")
    password = ask_password()
    set_up_terminal()
    try:
        Console(folder).run(host, password)
    except WrongPassword:
        print("The Pico didn't accept that password. Run this again to retry.")


if __name__ == "__main__":
    import pico_transfer  # here because pico_transfer imports this file too

    main()
