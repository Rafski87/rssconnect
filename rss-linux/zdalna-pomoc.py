#!/usr/bin/python3
# RSS Zdalna pomoc: okno dla osoby, która prosi o pomoc. Copyright 2026 RSS Company, licencja AGPL-3.0.
# Uruchamia silnik RSSConnect tylko na czas, gdy to okno jest otwarte. Nic nie zostaje po zamknięciu.
import json, locale, os, shutil, signal, subprocess, sys, tempfile
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gio, Gtk

VERSION = "0.1.0"
HERE = os.path.dirname(os.path.realpath(__file__))
ENGINE = os.environ.get("RSS_POMOC_SILNIK") or os.path.join(HERE, "silnik", "rssconnect")
T = {
    "pl": {
        "title": "Zdalna pomoc", "id": "Twoje ID", "pw": "Hasło jednorazowe", "copy": "Kopiuj", "copied": "Skopiowano",
        "how": "Podaj oba numery osobie, która ma Ci pomóc.",
        "warn": "Podawaj je tylko komuś, kogo znasz i do kogo masz zaufanie.",
        "start": "Uruchamiam…", "wait": "Łączę z serwerem. Sprawdź, czy komputer ma internet.", "ready": "Gotowe, czekam na połączenie",
        "busy": "Ktoś jest teraz połączony z tym komputerem", "stop": "Rozłącz", "new": "Nowe hasło", "close": "Zakończ",
        "end": "Zamknięcie tego okna kończy dostęp.", "fail": "Nie udało się uruchomić zdalnej pomocy.", "retry": "Spróbuj ponownie",
        "wayland": "System może zapytać o zgodę na udostępnienie ekranu.", "ask": "Zakończyć zdalną pomoc?",
        "ask2": "Osoba, która Ci pomaga, zostanie od razu rozłączona.", "no": "Anuluj", "min": "Minimalizuj", "lang": "English",
    },
    "en": {
        "title": "Remote help", "id": "Your ID", "pw": "One-time password", "copy": "Copy", "copied": "Copied",
        "how": "Give both numbers to the person who is going to help you.",
        "warn": "Share them only with someone you know and trust.",
        "start": "Starting…", "wait": "Connecting to the server. Check that this computer is online.", "ready": "Ready, waiting for a connection",
        "busy": "Someone is connected to this computer now", "stop": "Disconnect", "new": "New password", "close": "Finish",
        "end": "Closing this window ends the access.", "fail": "Remote help could not be started.", "retry": "Try again",
        "wayland": "The system may ask for permission to share the screen.", "ask": "End remote help?",
        "ask2": "The person helping you will be disconnected at once.", "no": "Cancel", "min": "Minimize", "lang": "Polski",
    },
}
CSS = b"""
window, dialog { background: #0a1122; }
.root { background-image: linear-gradient(to bottom, #0f1d38, #0a1122 120px); border: 1px solid #2a426a; }
label { color: #eaf1fc; font-size: 15px; }
.name { font-size: 20px; font-weight: bold; }
.dim { color: #93a6c4; font-size: 13px; }
.gold { color: #f2c14e; font-size: 13px; }
.card { background: #12213f; border: 1px solid #2a426a; border-radius: 12px; }
.big { color: #7dd3fc; font-size: 34px; font-weight: bold; }
button { background: #1a2d50; color: #eaf1fc; border: 1px solid #1a2d50; border-radius: 10px; padding: 9px 18px; box-shadow: none; text-shadow: none; -gtk-icon-shadow: none; outline-color: #7dd3fc; }
button label { font-size: 14px; }
button:hover { background: #26406e; }
button:disabled, button:disabled label { color: #7084a6; }
button.flat { background: transparent; border-color: transparent; padding: 7px 10px; }
button.flat:hover { background: #1a2d50; }
button.main { background: #38bdf8; border-color: #38bdf8; }
button.main label { color: #06101f; }
button.main:hover { background: #6bd0fb; }
.green { color: #4ade80; } .amber { color: #f2c14e; } .red { color: #f87171; }
"""


def pretty(n):
    n = str(n or "")
    if not n.isdigit():
        return n
    out = []
    while n:
        out.insert(0, n[-3:])
        n = n[:-3]
    return " ".join(out)


class Engine:
    """Silnik w osobnej grupie procesów i z ustawieniami w folderze tymczasowym."""

    def __init__(self, on_state, on_end):
        self.on_state, self.on_end, self.proc, self.dir, self.lang = on_state, on_end, None, None, "pl"

    def start(self, lang):
        self.stop()
        self.lang = lang
        self.dir = tempfile.mkdtemp(prefix="rss-pomoc-")
        env = dict(os.environ, XDG_CONFIG_HOME=self.dir, LC_ALL="pl_PL.UTF-8" if lang == "pl" else "en_US.UTF-8")
        try:
            self.proc = subprocess.Popen([ENGINE, "--rss-pomoc"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, env=env, start_new_session=True, cwd="/")
        except OSError:
            self.proc = None
            self.clean()
            GLib.idle_add(self.on_end)
            return
        p = self.proc
        os.set_blocking(p.stdout.fileno(), False)
        self.buf = b""
        GLib.io_add_watch(p.stdout.fileno(), GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP, self.read, p)

    def read(self, fd, cond, p):
        if p is not self.proc:
            return False
        try:
            data = os.read(fd, 65536)
        except BlockingIOError:
            return True
        if not data:
            self.stop()
            self.on_end()
            return False
        self.buf += data
        *lines, self.buf = self.buf.split(b"\n")
        for line in lines:
            try:
                s = json.loads(line)
                s = {"id": str(s["id"]), "password": str(s["password"]), "online": bool(s["online"]), "sessions": int(s["sessions"])}
            except (ValueError, KeyError, TypeError):
                continue
            self.on_state(s)
        return True

    def stop(self):
        p, self.proc = self.proc, None
        if p:
            for sig, wait in ((signal.SIGTERM, 2), (signal.SIGKILL, 2)):
                try:
                    os.killpg(p.pid, sig)
                except ProcessLookupError:
                    break
                try:
                    p.wait(wait)
                except subprocess.TimeoutExpired:
                    continue
            try:
                os.killpg(p.pid, signal.SIGKILL)  # okno sesji, gdyby zostało po silniku
            except ProcessLookupError:
                pass
            for f in (p.stdin, p.stdout):
                try:
                    f.close()
                except OSError:
                    pass
        self.clean()

    def clean(self):
        if self.dir:
            shutil.rmtree(self.dir, ignore_errors=True)
            self.dir = None


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, resizable=False, decorated=False, title="RSS")
        loc = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or locale.getlocale()[0] or "").lower()
        self.lang = "pl" if loc.startswith("pl") else "en"
        self.state, self.failed, self.tries = None, False, 0
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("delete-event", lambda *_: self.ask_close() or True)
        self.connect("key-press-event", lambda _w, e: e.keyval == Gdk.KEY_Escape and (self.ask_close() or True))
        self.engine = Engine(self.on_state, self.on_end)
        self.build()
        self.engine.start(self.lang)

    def t(self, k):
        return T[self.lang][k]

    def label(self, text="", *classes, wrap=False, x=0.0):
        l = Gtk.Label(label=text, xalign=x)
        for c in classes:
            l.get_style_context().add_class(c)
        if wrap:
            l.set_line_wrap(True)
            l.set_max_width_chars(52)
        return l

    def button(self, text, action, *classes, icon=None):
        b = Gtk.Button(label=None if icon else text)
        if icon:
            b.add(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON))
            b.set_tooltip_text(text)
            b.get_accessible().set_name(text)
        for c in classes:
            b.get_style_context().add_class(c)
        b.connect("clicked", lambda _b: action())
        return b

    def number_card(self, title, kind):
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        card.get_style_context().add_class("card")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin=16, margin_end=0)
        value = self.label("…", "big")
        inner.add(self.label(title, "dim"))
        inner.add(value)
        copy = self.button(self.t("copy"), lambda: self.copy(kind, copy))
        copy.set_valign(Gtk.Align.CENTER)
        copy.set_margin_end(16)
        copy.set_size_request(120, -1)
        card.pack_start(inner, True, True, 0)
        card.pack_end(copy, False, False, 0)
        return card, value, copy

    def build(self):
        old = self.get_child()
        if old:
            self.remove(old)
        self.set_title("RSS " + self.t("title"))
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.get_style_context().add_class("root")
        head = Gtk.Box(spacing=12, margin=16, margin_start=24, margin_end=12)
        try:
            head.add(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(os.path.join(HERE, "logo.png"), 56, 56)))
        except GLib.Error:
            pass
        head.add(self.label("RSS " + self.t("title"), "name"))
        head.pack_end(self.button(self.t("close"), self.ask_close, "flat", icon="window-close-symbolic"), False, False, 0)
        head.pack_end(self.button(self.t("min"), self.iconify, "flat", icon="window-minimize-symbolic"), False, False, 0)
        head.pack_end(self.button(self.t("lang"), self.switch, "flat"), False, False, 0)
        bar = Gtk.EventBox(visible_window=False)
        bar.add(head)
        bar.connect("button-press-event", lambda _w, e: e.button == 1 and self.begin_move_drag(1, int(e.x_root), int(e.y_root), e.time))
        root.add(bar)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=24, margin_top=8)
        body.set_size_request(520, -1)
        body.add(self.label(self.t("how"), wrap=True))
        c1, self.v_id, self.b_id = self.number_card(self.t("id"), "id")
        c2, self.v_pw, self.b_pw = self.number_card(self.t("pw"), "password")
        body.add(c1)
        body.add(c2)
        self.status = self.label("", wrap=True)
        body.add(self.status)
        body.add(self.label(self.t("warn"), "gold", wrap=True))
        if os.environ.get("XDG_SESSION_TYPE") == "wayland" or os.environ.get("WAYLAND_DISPLAY"):
            body.add(self.label(self.t("wayland"), "dim", wrap=True))
        foot = Gtk.Box(spacing=12, homogeneous=True, margin_top=4)
        self.act = self.button("", self.restart)
        foot.pack_start(self.act, True, True, 0)
        foot.pack_start(self.button(self.t("close"), self.ask_close, "main"), True, True, 0)
        body.add(foot)
        line = Gtk.Box(margin_top=2)
        line.pack_start(self.label(self.t("end"), "dim"), False, False, 0)
        line.pack_end(self.label("RSS Company · " + VERSION, "dim"), False, False, 0)
        body.add(line)
        root.add(body)
        self.add(root)
        self.draw()
        root.show_all()

    def draw(self):
        s = self.state
        on = bool(s and s["id"] and s["online"])
        self.v_id.set_text(pretty(s["id"]) if s and s["id"] else "…")
        self.v_pw.set_text(" ".join((s["password"][:4], s["password"][4:])) if on else "…")
        self.b_id.set_sensitive(bool(s and s["id"]))
        self.b_pw.set_sensitive(on)
        busy = bool(s and s["sessions"])
        text, color = (("fail", "red") if self.failed else ("busy", "green") if busy else ("ready", "green") if on else ("wait", "amber") if s else ("start", "amber"))
        c = self.status.get_style_context()
        for x in ("red", "green", "amber"):
            c.remove_class(x)
        c.add_class(color)
        self.status.set_text("● " + self.t(text))
        self.act.set_label(self.t("retry" if self.failed else "stop" if busy else "new"))
        self.act.set_sensitive(self.failed or s is not None)

    def on_state(self, s):
        self.state, self.failed = s, False
        if s["online"]:
            self.tries = 0
        self.draw()

    def on_end(self):
        self.state = None
        self.tries += 1
        if self.tries <= 3:
            GLib.timeout_add(1500, self.again)
        else:
            self.failed = True
        self.draw()
        return False

    def again(self):
        if not self.engine.proc and not self.failed:
            self.engine.start(self.lang)
        return False

    def restart(self):
        """Rozłączenie i nowe hasło to to samo: silnik startuje od zera."""
        self.state, self.failed, self.tries = None, False, 0
        self.draw()
        self.engine.start(self.lang)

    def switch(self):
        self.lang = "en" if self.lang == "pl" else "pl"
        self.build()

    def copy(self, kind, b):
        if not self.state:
            return
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.state[kind], -1)
        b.set_label(self.t("copied"))
        GLib.timeout_add(1500, lambda: b.set_label(self.t("copy")) and False)

    def ask_close(self):
        if self.state and self.state["sessions"]:
            d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE, text=self.t("ask"))
            d.format_secondary_text(self.t("ask2"))
            d.add_button(self.t("no"), Gtk.ResponseType.CANCEL)
            d.add_button(self.t("close"), Gtk.ResponseType.OK).get_style_context().add_class("main")
            ok = d.run() == Gtk.ResponseType.OK
            d.destroy()
            if not ok:
                return
        self.get_application().quit()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="dev.rsscompany.ZdalnaPomoc", flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.win = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        p = Gtk.CssProvider()
        p.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Gtk.Window.set_default_icon_name("rss-zdalna-pomoc")
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, s, lambda: self.quit() or False)

    def do_activate(self):
        if not self.win:
            self.win = Window(self)
        self.win.present()

    def do_shutdown(self):
        if self.win:
            self.win.engine.stop()
        Gtk.Application.do_shutdown(self)


if __name__ == "__main__":
    sys.exit(App().run(None))
