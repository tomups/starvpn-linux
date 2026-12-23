#!/bin/sh
# Adds the app and the command for the current user. They keep running from this folder, so do not delete it.
set -e
here=$(dirname "$(realpath "$0")")
data=${XDG_DATA_HOME:-$HOME/.local/share}
mkdir -p "$HOME/.local/bin" "$data/applications" "$data/icons/hicolor/scalable/apps"
ln -sf "$here/starvpn" "$here/starvpn-gui" "$HOME/.local/bin/"
ln -sf "$here/starvpn.svg" "$data/icons/hicolor/scalable/apps/"
cat > "$data/applications/starvpn.desktop" <<END
[Desktop Entry]
Type=Application
Name=StarVPN
Comment=Unofficial StarVPN app
Exec="$here/starvpn-gui"
Icon=starvpn
Categories=Network;
END
echo "Installed. Start StarVPN from your applications menu, or run starvpn-gui."
