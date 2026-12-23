Download the file for your distribution and install it from the folder it is in:

| Distribution | Install |
|---|---|
| Debian 12 or newer, Ubuntu 24.04 or newer, Mint 22 or newer | `sudo apt install ./starvpn_*_amd64.deb` |
| Fedora | `sudo dnf install ./starvpn-*.noarch.rpm` |
| openSUSE | `sudo zypper install --allow-unsigned-rpm ./starvpn-*.noarch.rpm` |
| Arch, CachyOS, Manjaro | `sudo pacman -U ./starvpn-*-any.pkg.tar.zst` |
| Others | `chmod +x StarVPN-*.AppImage`, then start it |

Then start Unofficial StarVPN Client from your applications menu, or see `starvpn --help`. The AppImage has the app
only, not the command, and needs NetworkManager with its OpenVPN plugin on the computer.

The `.deb` and the AppImage are for 64-bit PCs (x86-64). The packages are not signed and do not update themselves.
