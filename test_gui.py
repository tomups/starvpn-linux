#!/usr/bin/python3
"""Drives the app without a screen, NetworkManager or StarVPN: what they would do is faked below."""
import importlib.machinery, importlib.util, os, sys, tempfile, threading, time

home = tempfile.TemporaryDirectory()
os.environ |= {"XDG_CONFIG_HOME": home.name, "QT_QPA_PLATFORM": "offscreen", "QT_QPA_PLATFORMTHEME": "",
               "DBUS_SYSTEM_BUS_ADDRESS": "unix:path=/none", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/none"}
sys.dont_write_bytecode = True
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "starvpn-gui")
loader = importlib.machinery.SourceFileLoader("starvpn_gui", path)
gui = importlib.util.module_from_spec(importlib.util.spec_from_loader("starvpn_gui", loader))
loader.exec_module(gui)
core = gui.core


class World:
    up = alive = blocking = linked = premium = False
    fail = 0  # how many of the next dials fail
    dials, calls = [], []
    hang = None  # an Event that holds the next dial, until "nmcli connection delete" sets it


def api(path, **body):
    World.calls.append(path)
    if World.blocking and not World.up or World.up and not World.alive:
        raise core.Error("Could not reach StarVPN")
    if path == "/api/clients/link":
        return {}
    if path == "/api/clients/confirm":
        if body["code"] != "1234":
            raise core.Error("Invalid code")
        World.linked = World.premium = True
    if path == "/api/clients/unlink":
        World.linked = World.premium = False
    return {
        "/api/clients/info": {
            "ip": "203.0.113.7", "linked": World.linked, "email": "someone@example.com" if World.linked else "",
            "plan": {"name": "premium", "expiration_time": int(time.time()) + 10**7} if World.premium else None,
            "entitlements": {} if World.premium else
            {"bandwidth": {"metered": True, "used": 87 * 2**20, "limit": 500 * 2**20, "resets_at": 1767225600}}},
        "/api/configurations/app": {"locations": [
            {"code": c, "name": n} for c, n in (
                ("op", "Optimal Location"), ("us", "United States"), ("us-nyc", "New York"), ("us-lax", "Los Angeles"),
                ("au", "Australia"), ("br", "Brazil"), ("ca", "Canada"), ("fr", "France"), ("de", "Germany"),
                ("de-ber", "Berlin"), ("de-fra", "Frankfurt"), ("jp", "Japan"), ("es", "Spain"))]},
        "/api/configurations/vpn": {"servers": [{"addresses": ["198.51.100.1"]}]},
        "/api/geo-ip": {"country_name": "Germany" if World.up else "Spain",
                        "ip": "198.51.100.1" if World.up else "203.0.113.7"},
    }.get(path, {})


def dial(server, addr, proto):
    World.dials.append(proto)
    if World.hang:
        World.hang.wait(5)
        return "aborted"
    if World.fail:
        World.fail -= 1
        return "no reply"
    World.up = World.alive = True


def nmcli(*args, **kw):
    if args[:2] == ("connection", "delete") and World.hang:
        World.hang.set()


core.api, core.dial, core.nmcli = api, dial, nmcli
core.drop_tunnel = lambda: setattr(World, "up", False)
core.is_active, core.relay_alive = lambda: World.up, lambda: World.up and World.alive
core.is_blocking = lambda: World.blocking
core.set_kill_switch = lambda on: setattr(World, "blocking", on)
gui.Vpn.RETRY, gui.Vpn.WATCH = .5, .1

app = gui.QApplication([])
app.setStyle("Fusion")
run = gui.Runner()
vpn = gui.Vpn(run)
window = gui.Window(vpn, run)
tray = gui.Tray(vpn, window)
notices = []
vpn.notice.connect(notices.append)


def until(condition, what, limit=5):
    end = time.time() + limit
    while not condition():
        assert time.time() < end, f"{what}: {vpn.status}, wanted {vpn.wanted}, error {vpn.error!r}, {World.dials}"
        app.processEvents()
        time.sleep(.005)


def status(name):
    until(lambda: vpn.status == name, f"never got to {name}")


def drop(reason):
    World.up = False
    vpn.on_vpn_state(7, reason)


def shot(name):
    """With a folder as argument, leaves pictures of the pages there."""
    if len(sys.argv) > 1:
        end = time.time() + .4
        while time.time() < end:
            app.processEvents()
        window.grab().save(os.path.join(sys.argv[1], name + ".png"))


window.show()
vpn.start()
until(lambda: window.locations, "account not loaded")
shot("off")

# Falls back from UDP to TCP
World.fail = 1
window.toggle()
status("connected")
assert World.dials == ["udp", "tcp"] and core.load_state()["session"]["location"] == "op"
until(lambda: window.geo.get("country_name") == "Germany", "address not refreshed")
shot("on")
window.toggle()
status("disconnected")
assert not World.up and "session" not in core.load_state()

# A first attempt that fails says why and stops
World.fail = 2
window.toggle()
until(lambda: vpn.error and not vpn.busy, "no error")
assert vpn.status == "disconnected" and "no reply" in window.under.text()
shot("error")

# Giving up while it is still dialling
World.hang = threading.Event()
window.toggle()
until(lambda: vpn.progress, "never dialled")
shot("connecting")
window.toggle()
status("disconnected")
World.hang = None
assert not World.up and not vpn.error

# The free plan only has the optimal location: picking another one leads to the account page
window.choose("de")
assert vpn.wanted is None and window.pages.currentWidget() is window.account
shot("free")

# Signing in
window.open(window.sign_in)
window.email.setText("nonsense")
window.sign_in_step()
assert window.sign_in_error.text() and "/api/clients/link" not in World.calls
window.email.setText("someone@example.com")
window.sign_in_step()
until(lambda: not window.code.isHidden(), "code not asked for")
window.code.setText("0000")
window.sign_in_step()
until(lambda: "Invalid code" in window.sign_in_error.text(), "wrong code accepted")
shot("code")
window.code.setText("1234")
window.sign_in_step()
until(lambda: core.is_premium(window.info), "not signed in")
window.open_account()
shot("premium")

# Dropped with the kill switch on: stays blocked, does not need the API, and gets back up
gui.save_setting("kill_switch", True)
window.choose("de")
status("connected")
assert World.blocking
World.dials.clear()
World.calls.clear()
World.fail = 3
drop(7)
status("blocked")
assert World.blocking and len(notices) == 1
shot("blocked")
status("connecting")
status("blocked")
assert World.blocking
status("connected")
assert World.dials == ["udp", "tcp", "udp", "tcp"] and vpn.wanted == "de" and not vpn.error
assert "/api/configurations/vpn" not in World.calls

# Changing location while connected, and turning the kill switch off
window.choose("us-nyc")
until(lambda: vpn.current == "us-nyc", "location not changed")
assert gui.setting("recent") == ["us-nyc", "de"] and World.blocking
gui.save_setting("kill_switch", False)
vpn.step()
until(lambda: not vpn.busy, "kill switch stuck")
assert World.up and not World.blocking

# The server dies, which NetworkManager does not notice: the app does, and clears the dead tunnel to redial
World.dials.clear()
World.alive = False
until(lambda: World.dials, "dead server not noticed")
status("connected")
assert World.alive and vpn.wanted == "us-nyc" and len(notices) == 2

# Turned off from outside the app: stays off
drop(vpn.USER_DISCONNECTED)
status("disconnected")
assert vpn.wanted is None and len(notices) == 2

# Turned on from outside: the app follows, and keeps the kill switch it finds
core.connect("fr", core.find_servers("fr", ["udp"]), kill_switch=True, progress=notices.append)
vpn.on_vpn_state(5, 1)
status("connected")
assert vpn.wanted == "fr" and World.blocking and gui.setting("kill_switch")
core.disconnect()
vpn.on_vpn_state(7, 2)
status("disconnected")

# Started while a tunnel from before is dead: picks it up
core.connect("fr", core.find_servers("fr", ["udp"]), progress=notices.append)
World.alive = False
vpn.start()
status("connected")
assert vpn.wanted == "fr" and World.alive
window.toggle()
status("disconnected")

# Search and cities
window.open_places()
shown = lambda: [r.code for r in window.rows if not r.isHidden()]
assert "us" in shown() and "us-nyc" not in shown()
window.unfold("us")
assert "us-nyc" in shown() and "de-ber" not in shown()
shot("places")
window.search.setText("berl")
assert shown() == ["de-ber"]
shot("search")
window.search.setText("zzz")
assert not shown() and not window.nothing.isHidden()
window.search.clear()

# The other pages, in both looks
for look in "dark", "light":
    gui.save_setting("theme", look)
    gui.apply_theme()
    window.build()
    assert gui.is_dark() == (look == "dark")
    for name in "options", "app_options", "menu", "sign_in", "home", "places":
        window.open(getattr(window, name))
        shot(f"{look}-{name}")
window.reconnect.click()
assert os.path.exists(gui.AUTOSTART) and window.autostart.isChecked()
os.environ["STARVPN_EXEC"] = "/home/someone/StarVPN.AppImage"
gui.set_autostart(True)
assert 'Exec="/home/someone/StarVPN.AppImage" --tray' in open(gui.AUTOSTART).read()
window.autostart.click()
assert not os.path.exists(gui.AUTOSTART) and not window.reconnect.isChecked()

# Quitting turns the VPN off first
window.choose("de")
status("connected")
gui.QTimer.singleShot(0, window.quit)
gui.QTimer.singleShot(5000, lambda: app.exit(1))
assert app.exec() == 0 and not World.up and not World.blocking
print("ok")
