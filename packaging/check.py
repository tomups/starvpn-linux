"""Run by test.sh in the container: looks for libraries that opening a window would need. FOLDER is the app's."""
import glob, subprocess, sys

vendor = sys.argv[1] + "/vendor"
bundled = glob.glob(vendor + "/**/*.so*", recursive=True)
plugins = bundled or glob.glob("/usr/lib*/**/plugins/*/*.so", recursive=True)
assert any("libqxcb.so" in p for p in plugins) and any("libqwayland" in p for p in plugins)
bad = []
for path in plugins:
    lines = subprocess.run(["ldd", path], capture_output=True, text=True).stdout.splitlines()
    missing = [line.split()[0] for line in lines if "not found" in line]
    # The rest is optional, such as the GTK theme, unless it is a piece that build.sh should not have dropped.
    if "/platforms/" in path or "/wayland-" in path:
        bad += [(path, m) for m in missing]
    elif bundled:
        bad += [(path, m) for m in missing if m.startswith(("libQt6", "libicu", "libpyside", "libshiboken"))]
sys.exit("\n".join(f"{path} needs {m}" for path, m in bad) or 0)
