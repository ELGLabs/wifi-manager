# Wi-Fi Manager for OmegaPI

The **OmegaPI** branch ports the Onion Wi-Fi setup commands to Debian 12.
The original OpenWrt scripts are under `bin/`. The Debian commands use
`omega wifi` through a separate process, so the web console and native
utilities use the same profiles and radio lock.

## On a Persistent card

Run `wifisetup` for the interactive menu, or use the following commands.

```sh
wifisetup scan
wifisetup add -ssid "Home" -encr psk2
wifisetup list
wifisetup info -ssid "Home"
wifisetup priority -ssid "Home" -move top
wifisetup -ap edit -ssid "MyOmega" -encr psk2
wifi status
```

Enter the passphrase when prompted. Scripts can pipe a line to
`--password-stdin`. The legacy `-password` flag exposes its argument in
shell history and process listings. Listings never print keys.

Use `--no-reload` to stage edits and `wifi reload` to apply them. Otherwise
changes restart the radio and can disconnect SSH. The AP follows the router's
channel. Use WPA2 Personal, 2.4 GHz, channels 1–11. Saved profiles require
the Persistent image. Use `omega wifi` for temporary connections in RAM.

On the development branch, a saved station may be pinned to a single radio
when several access points share an SSID. For example, run
`wifisetup --no-reload edit -ssid Home -bssid 02:00:00:00:00:01` with your
router's actual BSSID. Use `-bssid auto` to allow roaming again. Editing only
the BSSID preserves the saved passphrase. Check the saved entry with
`wifisetup info -ssid Home`. Run `wifi reload` when ready to reconnect.

## Build and test

OmegaPI installs `omegapi/wifi_setup.py` as `wifisetup` with aliases
`wifi`, `wifimanager` and `wifi-manager`. It needs the matching
[OmegaPI](https://github.com/ELGLabs/OmegaPI) image. Run the host tests
with `python3 -m unittest discover -s omegapi`.

[GPL-3.0](LICENSE) · [Upstream](https://github.com/OnionIoT/wifi-manager)

## Original OpenWrt notes

# wifi-manager
Wifi manager utilities for the Omega


# Use
wifi-manager.sh
Wifi manager script is a bash script that attempts to
connect to configured networks as listed in priority.

needs following packages installed:
1) ubus
2) uci
3) iwinfo
4) wifisetup
5) wifi

## Testing Functions

```
ubus call onion wifi-scan '{"device":"ra0"}'
```
