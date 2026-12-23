#!/usr/bin/python3
"""Run: python3 test_starvpn.py"""
import base64, contextlib, importlib.machinery, importlib.util, io, json, os, socket, subprocess, sys, threading, time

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
threading.Thread(target=starvpn.pump, args=(local, remote, enc, dec, True, time.monotonic() + 5), daemon=True).start()
vpn.sendall(b"\x00\x05hello")
assert server.recv(100) == b"\x00\x05" + enc(b"hello")
server.sendall(b"\x00\x05" + enc(b"world"))
assert vpn.recv(100) == b"\x00\x05world"

# A server that goes silent ends the relay, however much OpenVPN keeps trying. One that talks does not.
starvpn.SILENCE = .4


def start_relay(proto, port):
    sys.stdin = io.StringIO(json.dumps({"secret": KEY.decode(), "proto": proto, "addr": "127.0.0.1", "port": port}))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        thread = threading.Thread(target=starvpn.relay, daemon=True)
        thread.start()
        while not out.getvalue():
            time.sleep(.01)
    return thread, int(out.getvalue())


server, client = (socket.socket(socket.AF_INET, socket.SOCK_DGRAM) for _ in range(2))
server.bind(("127.0.0.1", 0))
thread, port = start_relay("udp", server.getsockname()[1])
for i in range(20):
    client.sendto(b"ping", ("127.0.0.1", port))
    data, addr = server.recvfrom(100)
    server.sendto(data, addr)
    time.sleep(.05)
assert thread.is_alive()
quiet = time.time()
while thread.is_alive():
    assert time.time() - quiet < 2, "udp relay outlived its server"
    client.sendto(b"ping", ("127.0.0.1", port))
    time.sleep(.05)
assert time.time() - quiet > .3

server = socket.create_server(("127.0.0.1", 0))
threading.Thread(target=lambda: [server.accept()[0].close() for _ in range(1000)], daemon=True).start()
thread, port = start_relay("tcp", server.getsockname()[1])
quiet = time.time()
while thread.is_alive():
    assert time.time() - quiet < 2, "tcp relay outlived its server"
    with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", port), 1) as client:
        client.recv(1)

# "secured" replies are decrypted
secret = subprocess.run(["openssl", "enc", "-aes-128-cbc", "-K", starvpn.KEY, "-iv", starvpn.IV], check=True,
                        input=b'{"plan": "free"}', stdout=subprocess.PIPE).stdout
starvpn.post = lambda *args: {"secured": True, "data": base64.b64encode(secret).decode()}
starvpn.load_state = lambda: {"hash": "0", "token": "t"}
assert starvpn.api("/api/clients/info") == {"plan": "free"}

# A relay that is gone, or whose number now belongs to another program, does not count as alive
starvpn.load_state = lambda: {"relay": relay}
for relay in None, os.getpid(), 2**22 + 1:
    assert not starvpn.relay_alive()

print("ok")
