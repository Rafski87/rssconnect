#!/bin/bash
# Próba na czystym systemie: instalacja .deb, okno, połączenie drugim silnikiem, zakończenie.
set -uo pipefail
O=$(realpath "$1"); mkdir -p "$2"; W=$(realpath "$2"); exec > >(tee "$W/dziennik.txt") 2>&1
ZLE=0; ok(){ if eval "$2"; then echo "ok   $1"; else echo "ZLE  $1"; ZLE=1; fi; }
sudo apt-get update -qq; sudo apt-get install -y -qq "$O"/rss-zdalna-pomoc_*.deb >/dev/null 2>"$W/apt.txt"; ok "instalacja pakietu" "dpkg -s rss-zdalna-pomoc | grep -q 'Status: install ok installed'"
sudo apt-get install -y -qq xvfb xdotool imagemagick openbox dbus-x11 adwaita-icon-theme x11-apps xterm x11-xserver-utils >/dev/null
S=/opt/rss-company/zdalna-pomoc/silnik; ldd $S/rssconnect $S/lib/*.so > /tmp/ldd.txt 2>/dev/null; ok "wszystkie biblioteki sa" "! grep 'not found' /tmp/ldd.txt | grep -v libflutter_linux_gtk"
for n in 21 22; do Xvfb :$n -screen 0 1280x800x24 +extension GLX +extension RANDR >/dev/null 2>&1 & sleep 1; DISPLAY=:$n openbox >/dev/null 2>&1 & done; sleep 2
export LIBGL_ALWAYS_SOFTWARE=1 XDG_SESSION_TYPE=x11; unset WAYLAND_DISPLAY
DISPLAY=:21 xsetroot -solid '#204060' 2>/dev/null; DISPLAY=:21 xterm -geometry 60x10+20+20 -e 'echo RSS PROBA EKRANU; sleep 999' &
DISPLAY=:21 LANG=pl_PL.UTF-8 dbus-run-session rss-zdalna-pomoc > "$W/okno.txt" 2>&1 & 
sleep 25; DISPLAY=:21 import -window root "$W/1-okno.png"
ok "silnik dziala" "pgrep -f 'rssconnect --rss-pomoc'"; ok "ustawienia tylko w folderze tymczasowym" "ls -d /tmp/rss-pomoc-*/rssconnect && ! ls ~/.config/rssconnect"
C=$(ls -d /tmp/rss-pomoc-*/rssconnect | head -1); ls -la "$C"; cat "$C"/*2.toml
# drugi silnik (osoba pomagająca) laczy sie po adresie; haslo bierze ze schowka po kliknieciu "Kopiuj"
read X Y < <(DISPLAY=:21 xdotool search --name 'RSS Zdalna pomoc' getwindowgeometry --shell | awk -F= '/^X/{x=$2}/^Y/{y=$2}END{print x,y}'); echo "okno w $X $Y"
DISPLAY=:21 xdotool mousemove $((X+467)) $((Y+279)) click 1; sleep 1; sudo apt-get install -y -qq xclip >/dev/null; H=$(DISPLAY=:21 timeout 5 xclip -o -selection clipboard -t UTF8_STRING); ok "haslo ma 8 cyfr" "[[ '$H' =~ ^[0-9]{8}$ ]]"
ss -ltnp 2>/dev/null | grep rssconnect
ok "bez serwera z zewnatrz nic nie nasluchuje dla obcych" "! ss -ltn | grep -q ':21118 '"
echo "--- zamkniecie"
pkill -TERM -f bin/rss-zdalna-pomoc; sleep 4
ok "po zamknieciu silnik nie dziala" "! pgrep -f 'rssconnect --rss-pomoc'"; ok "po zamknieciu nic nie zostaje" "! ls -d /tmp/rss-pomoc-*"
echo "--- prawdziwe polaczenie po adresie (wlaczone tylko na czas proby)"
printf '#!/bin/bash\nmkdir -p "$XDG_CONFIG_HOME/rssconnect"; printf "[options]\\ndirect-server = '"'"'Y'"'"'\\n" > "$XDG_CONFIG_HOME/rssconnect/RSSConnect2.toml"; exec %s/rssconnect "$@"\n' $S > /tmp/silnik-proba; chmod +x /tmp/silnik-proba; cat /tmp/silnik-proba
DISPLAY=:21 LANG=pl_PL.UTF-8 RSS_POMOC_SILNIK=/tmp/silnik-proba dbus-run-session rss-zdalna-pomoc > "$W/okno2.txt" 2>&1 &
sleep 20; DISPLAY=:21 xdotool mousemove $((X+467)) $((Y+279)) click 1; sleep 1; H=$(DISPLAY=:21 timeout 5 xclip -o -selection clipboard -t UTF8_STRING); ok "nowe haslo" "[[ '$H' =~ ^[0-9]{8}$ ]]"; ss -ltn | grep 21118
sudo useradd -m drugi; DISPLAY=:22 xhost +local: >/dev/null 2>&1 || true
laczy(){ sudo -u drugi env HOME=/home/drugi DISPLAY=:22 LIBGL_ALWAYS_SOFTWARE=1 XDG_SESSION_TYPE=x11 LANG=pl_PL.UTF-8 dbus-run-session $S/rssconnect --connect 127.0.0.1:21118 --password "$1" > "$W/drugi.txt" 2>&1 & }
laczy 00000000; sleep 20; DISPLAY=:22 import -window root "$W/3-zle-haslo.png"; DISPLAY=:21 import -window root "$W/3-zle-haslo-u-proszacego.png"; sudo pkill -u drugi; sleep 3
laczy "$H"; sleep 25; DISPLAY=:22 import -window root "$W/4-pomagajacy.png"; DISPLAY=:21 import -window root "$W/4-proszacy.png"
DISPLAY=:21 xdotool mousemove $((X+150)) $((Y+423)) click 1; sleep 8; DISPLAY=:22 import -window root "$W/5-po-rozlacz-pomagajacy.png"; DISPLAY=:21 import -window root "$W/5-po-rozlacz.png"
sudo pkill -u drugi; pkill -TERM -f bin/rss-zdalna-pomoc; sleep 4; ok "po polaczeniu wszystko zamkniete" "! pgrep -f silnik/rssconnect"
sudo cp -r /home/drugi/.local/share/logs/RSSConnect "$W/logi-drugi" 2>/dev/null; sudo chown -R $(id -u) "$W"
echo "--- program pada (kill -9)"
DISPLAY=:21 LANG=en_US.UTF-8 dbus-run-session rss-zdalna-pomoc >/dev/null 2>&1 & sleep 15; DISPLAY=:21 import -window root "$W/2-okno-en.png"; pkill -KILL -f bin/rss-zdalna-pomoc; sleep 4; ok "po awarii okna dostep tez sie konczy" "! pgrep -f 'rssconnect --rss-pomoc'"
echo "WYNIK: $ZLE"; cp -r ~/.local/share/logs/RSSConnect "$W/logi" 2>/dev/null; exit $ZLE
