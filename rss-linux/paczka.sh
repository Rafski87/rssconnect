#!/bin/bash
# Składa pakiet .deb. Użycie: paczka.sh FOLDER_Z_SILNIKIEM KATALOG_WYNIKU
set -euo pipefail
S=$(realpath "$1"); W=$(realpath -m "$2"); D=$(cd "$(dirname "$0")" && pwd); V=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$D/zdalna-pomoc.py")
P=$(mktemp -d); trap 'rm -rf "$P"' EXIT; chmod 755 "$P"; O="$P/opt/rss-company/zdalna-pomoc"
install -d "$O" "$P/usr/bin" "$P/usr/share/applications" "$P/usr/share/icons/hicolor/256x256/apps" "$P/usr/share/doc/rss-zdalna-pomoc" "$P/DEBIAN" "$W"
cp -r "$S" "$O/silnik"; mv "$O/silnik/rustdesk" "$O/silnik/rssconnect"
install -m755 "$D/zdalna-pomoc.py" "$O/"; install -m644 "$D/logo.png" "$O/"
ln -s /opt/rss-company/zdalna-pomoc/zdalna-pomoc.py "$P/usr/bin/rss-zdalna-pomoc"
install -m644 "$D/rss-zdalna-pomoc.desktop" "$P/usr/share/applications/"
install -m644 "$D/../res/128x128@2x.png" "$P/usr/share/icons/hicolor/256x256/apps/rss-zdalna-pomoc.png"
install -m644 "$D/../LICENCE" "$P/usr/share/doc/rss-zdalna-pomoc/copyright"
{ cat "$D/../NOTICE-RSS.md"; echo; echo "Kod tego wydania / Source code: https://github.com/${GITHUB_REPOSITORY:-Rafski87/rssconnect}/tree/${GITHUB_SHA:-rss-linux}"; } > "$P/usr/share/doc/rss-zdalna-pomoc/NOTICE.md"
chmod -R u+rwX,go+rX,go-w "$P"
cat > "$P/DEBIAN/control" <<C
Package: rss-zdalna-pomoc
Version: $V
Section: net
Priority: optional
Architecture: amd64
Maintainer: RSS Company <office@rsscompany.dev>
Homepage: https://rsscompany.dev
Installed-Size: $(du -sk "$P" | cut -f1)
Depends: python3 (>= 3.7), python3-gi, gir1.2-gtk-3.0, libgtk-3-0t64 | libgtk-3-0, libxcb-randr0, libxdo3 | libxdo4, libxfixes3, libxcb-shape0, libxcb-xfixes0, libasound2t64 | libasound2, libsystemd0, libpulse0, libva2, libva-drm2, libva-x11-2, libgstreamer1.0-0, libgstreamer-plugins-base1.0-0, libegl1, libgles2, libgl1
Recommends: libayatana-appindicator3-1, gstreamer1.0-pipewire
Description: RSS Zdalna pomoc (RSS Remote help)
 Pozwala zaufanej osobie pomoc na tym komputerze po podaniu ID i hasla jednorazowego.
 Dostep dziala tylko wtedy, gdy okno programu jest otwarte.
C
F="$W/rss-zdalna-pomoc_${V}_amd64.deb"; dpkg-deb --root-owner-group -Zxz -b "$P" "$F"; (cd "$W"; sha256sum "$(basename "$F")" | tee SHA256.txt)
