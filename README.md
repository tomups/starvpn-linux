# Unofficial StarVPN Client for Linux

An unofficial [StarVPN](https://starvpnapp.com) app for Linux, with a window, a tray icon and a command. It does not
need root.

![The app connected, choosing a location, and its settings](screenshot.png)

## Install

Download the file for your distribution from the [latest release](https://github.com/tomups/starvpn-linux/releases/latest)
and install it from the folder it is in:

| Distribution | Install |
|---|---|
| Debian 12 or newer, Ubuntu 24.04 or newer, Mint 22 or newer | `sudo apt install ./starvpn_*_amd64.deb` |
| Fedora | `sudo dnf install ./starvpn-*.noarch.rpm` |
| openSUSE | `sudo zypper install --allow-unsigned-rpm ./starvpn-*.noarch.rpm` |
| Arch, CachyOS, Manjaro | `sudo pacman -U ./starvpn-*-any.pkg.tar.zst` |
| Others | `chmod +x StarVPN-*.AppImage`, then start it |

The AppImage has the app only, not the command, and needs NetworkManager with its OpenVPN plugin, `openssl` and `ip` on
the computer. The `.deb` and the AppImage are for 64-bit PCs (x86-64).

There is no Flatpak: the app works through the computer's own NetworkManager and OpenVPN, which a Flatpak can neither
include nor reach without giving up its sandbox.

### From source

It needs NetworkManager with its OpenVPN plugin, `openssl`, `ip`, and Python 3.11 or newer with PySide6 (only for the
app, not for the command). On Arch: `networkmanager-openvpn pyside6 qt6-svg noto-fonts-emoji`. Then:

    git clone https://github.com/tomups/starvpn-linux
    ./starvpn-linux/install.sh

The installer only adds links for your user, so keep the folder. Update with `git pull`.

## The app

It works like StarVPN's own: a switch, a location list with search, sign-in with an emailed code, and settings for
protocol, kill switch, theme and starting at login. Closing the window leaves it in the tray; Quit turns the VPN off.

What it does differently:

- **Kill switch** that is already in place while connected and stays on during reconnects.
- **Reconnects** by itself when the VPN drops, and keeps trying until you turn it off. A server that goes silent counts
  as a drop after about a minute.
- **Auto protocol** tries UDP, then TCP.
- Shows recent locations and the data used on the free plan, and the tray menu can connect and change location.
- Notices a connection made or ended by the command below.

It cannot delete your StarVPN account or buy a plan; that is on their site.

## The command

    starvpn login you@example.com    # StarVPN emails you a code
    starvpn locations
    starvpn connect us               # no location = optimal, which is all the free plan has
    starvpn connect --kill-switch
    starvpn connect --tcp            # skip UDP
    starvpn status
    starvpn disconnect

The command does not reconnect by itself; the app does. If the server goes silent, run `connect` again.

## Good to know

- The connection also shows up in NetworkManager applets as `starvpn`.
- With the kill switch on, only your local network and the VPN server are reachable while the VPN is down. If the app
  is not there to turn it off, `starvpn disconnect` does it, and so does a restart.
- IPv6 is unreachable while connected. StarVPN's servers are IPv4 only, so it would leak otherwise.
- The device ID and login token are in `~/.config/starvpn/state.json`. Keep that file private.

## How it works

Worked out from the official Windows client, version 26.23.0.

1. The device registers with a random ID at `/api/auth` and gets a token. Replies are AES-encrypted with a key that
   ships in the official client.
2. `/api/configurations/vpn` returns an OpenVPN profile, a username and password, and a `secret`.
3. The servers ignore plain OpenVPN packets. Each one has to be XOR-scrambled with `secret`, using the `obfuscate`
   scheme from Tunnelblick's patch with the two directions swapped. A small local relay does that, so the stock
   OpenVPN works unpatched.

StarVPN offers Linux devices only OpenVPN, not the AmneziaWG and Xray protocols its other apps have.

The kill switch and the leak protection are plain routes in NetworkManager connections, so they need no root either.

Tests, which do not touch your network: `./test_starvpn.py` and `./test_gui.py`

`packaging/build.sh 1.0` builds the packages and `packaging/test.sh debian:13` tries them in a container. GitHub does
both for every change, and releases the result when a tag such as `v1.1` is pushed.

## Licence

[MIT](LICENSE). This project is not affiliated with StarVPN.
