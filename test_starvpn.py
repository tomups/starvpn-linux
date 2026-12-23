#!/usr/bin/python3
"""Run: python3 test_starvpn.py"""
import importlib.machinery, importlib.util, os, socket, threading

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "starvpn")
loader = importlib.machinery.SourceFileLoader("starvpn", path)
starvpn = importlib.util.module_from_spec(importlib.util.spec_from_loader("starvpn", loader))
loader.exec_module(starvpn)

KEY = b"0123456789abcdef"


def reference_receive(data):
    """Byte-by-byte copy of the receive routine in the official client's ovpn3shim.dll."""
    b = bytearray(data)
    for i in range(len(b)):
        b[i] ^= KEY[i % len(KEY)]
    for i in range(len(b)):
        b[i] ^= (i + 1) & 255
    b[1:] = b[1:][::-1]
    for i in range(len(b)):
        b[i] ^= (i + 1) & 255
    return bytes(b)


enc, dec = starvpn.scrambler(KEY)
for size in (0, 1, 2, 3, 15, 16, 17, 255, 256, 1500, 65535):
    packet = os.urandom(size)
    assert dec(packet) == reference_receive(packet), size
    assert dec(enc(packet)) == packet, size

# A TCP read can end anywhere, including inside the length prefix.
stream, buf, got = b"\x00\x03abc\x00\x00\x00\x02de", bytearray(), []
for i in range(len(stream)):
    buf += stream[i:i + 1]
    got += starvpn.frames(buf)
assert got == [b"abc", b"", b"de"] and not buf

# Through the relay loop: what OpenVPN sends arrives scrambled, and the reply comes back clear.
vpn, local = socket.socketpair()
remote, server = socket.socketpair()
threading.Thread(target=starvpn.pump, args=(local, remote, enc, dec, True), daemon=True).start()
vpn.sendall(b"\x00\x05hello")
assert server.recv(100) == b"\x00\x05" + enc(b"hello")
server.sendall(b"\x00\x05" + enc(b"world"))
assert vpn.recv(100) == b"\x00\x05world"

print("ok")
