"""Picks the Wi-Fi network when the Pico powers up.

CircuitPython only remembers one network (CIRCUITPY_WIFI_SSID in settings.toml). This looks
for the networks listed in settings.toml as WIFI_1_NAME / WIFI_1_PASSWORD, WIFI_2_NAME ...
If the first one it can see isn't the current one, it changes the setting and restarts once.
The result is saved in boot_out.txt.
"""

import os

SETTINGS = "/settings.toml"
SPARE = "/settings.new"
MAX_NETWORKS = 9
SCANS = 3  # a single scan can miss a network


def known_networks():
    """list of (name, password) from settings.toml, in the order they are numbered"""
    networks = []
    for i in range(1, MAX_NETWORKS + 1):
        name = os.getenv("WIFI_{}_NAME".format(i))
        password = os.getenv("WIFI_{}_PASSWORD".format(i))
        if name and password:
            networks.append((name, password))
    return networks


def first_visible(radio, networks):
    """the first network on the list that is in range, or None"""
    seen = set()
    for _ in range(SCANS):
        for found in radio.start_scanning_networks():
            seen.add(found.ssid)
        radio.stop_scanning_networks()
        if networks[0][0] in seen:
            break
    for network in networks:
        if network[0] in seen:
            return network
    return None


def quoted(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def with_network(lines, name, password):
    """the lines of settings.toml with the current network changed, and the rest untouched"""
    new = {"CIRCUITPY_WIFI_SSID": quoted(name), "CIRCUITPY_WIFI_PASSWORD": quoted(password)}
    result = []
    for line in lines:
        key = line.split("=")[0].strip()
        if key in new:
            line = key + " = " + new.pop(key) + "\n"
        elif not line.endswith("\n"):
            line += "\n"
        result.append(line)
    for key in new:
        result.append(key + " = " + new[key] + "\n")
    return result


def save(name, password):
    import storage

    storage.remount("/", readonly=False)
    try:
        with open(SETTINGS) as file:
            lines = file.readlines()
        with open(SPARE, "w") as file:
            for line in with_network(lines, name, password):
                file.write(line)
        os.remove(SETTINGS)
        os.rename(SPARE, SETTINGS)
        os.sync()
    finally:
        storage.remount("/", readonly=True)


def restore_settings():
    """finishes the job if the power went out between removing the old file and renaming"""
    files = os.listdir("/")
    if "settings.new" in files and "settings.toml" not in files:
        import microcontroller
        import storage

        storage.remount("/", readonly=False)
        os.rename(SPARE, SETTINGS)
        os.sync()
        microcontroller.reset()


def choose_network():
    import microcontroller
    import wifi

    restore_settings()
    networks = known_networks()
    if not networks:
        print("Wi-Fi: no WIFI_1_NAME in settings.toml")
        return
    if wifi.radio.connected:
        print("Wi-Fi: already connected")
        return
    choice = first_visible(wifi.radio, networks)
    if choice is None:
        print("Wi-Fi: none of the known networks are in range")
        return
    current = (os.getenv("CIRCUITPY_WIFI_SSID"), os.getenv("CIRCUITPY_WIFI_PASSWORD"))
    if choice == current:
        print("Wi-Fi: using", choice[0], "(if it never connects, check its password)")
        return
    print("Wi-Fi: switching to", choice[0])
    save(*choice)
    microcontroller.reset()


try:
    choose_network()
except Exception as error:  # a Wi-Fi problem must never stop the robot's own code
    print("Wi-Fi:", repr(error))
