# starvpn

Unofficial StarVPN client for Linux. One Python file, no Python packages, no root.

Needs NetworkManager with its OpenVPN plugin, `openssl`, `ip` and Python 3.11+:

    sudo pacman -S networkmanager-openvpn          # Arch
    sudo apt install network-manager-openvpn       # Debian, Ubuntu

Install:

    ln -s "$PWD/starvpn" ~/.local/bin/starvpn

Use:

    starvpn login you@example.com    # StarVPN emails you a code
    starvpn locations
    starvpn connect us-ny            # no location = optimal
    starvpn connect us-ny --tcp      # for networks that block UDP
    starvpn status
    starvpn disconnect

The connection also shows up in NetworkManager applets as `starvpn`.

## Good to know

- There is no kill switch. If the VPN drops, traffic goes out over the normal connection.
- It does not reconnect by itself, for example after suspend or changing Wi-Fi. Run `connect` again.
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

Test: `python3 test_starvpn.py`
