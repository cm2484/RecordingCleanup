"""Enigma2 UI and scheduling for RecordingCleanup 1.0.2."""
import os
import time
import json
from datetime import date
from enigma import eTimer, getDesktop
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Screens.ChoiceBox import ChoiceBox
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Components.ActionMap import ActionMap
from Components.MenuList import MenuList
from Components.Label import Label
from Components.ScrollLabel import ScrollLabel
from . import engine

NAME = "RecordingCleanup"
VERSION = "1.0.2"
CONFIG = "/etc/enigma2/recordingcleanup.json"
LOG = "/etc/enigma2/recordingcleanup.log"
STATE = "/etc/enigma2/recordingcleanup-last-run.json"
# Only examine the local clock every 30 seconds. No HDD/config I/O on ordinary ticks.
# This also handles NTP and summer/winter time without stale 24-hour timers.
CLOCK_INTERVAL = 30 * 1000
_daily_time = None
_last_attempt = None
_session = None
_timer = None
BROWSE_ROOT = "/media"
MODES = {"count": "Neueste X behalten", "age": "Älter als X Tage", "both": "Anzahl ODER Alter"}

def log(message):
    line = time.strftime("%Y-%m-%d %H:%M:%S") + " " + str(message).replace("\n", " ") + "\n"
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 256 * 1024:
            os.replace(LOG, LOG + ".old")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        # Fail before any deletion if logging cannot be performed.
        raise

def idle(session):
    try:
        nav = session.nav
        if nav.getRecordings():
            return False
        ref = nav.getCurrentlyPlayingServiceReference()
        if ref is not None and ref.getPath():
            # Any file, timeshift export or stream may be playing. Err on side of caution.
            return False
        return True
    except Exception:
        return False

def run(session):
    data = engine.load_config(CONFIG)
    if not idle(session):
        return "Keine Bereinigung: Aufnahme oder Wiedergabe aktiv."
    count, errors = 0, []
    for rule in data["rules"]:
        if not idle(session):
            break
        try:
            count += engine.apply(rule, lambda: idle(session), log)
        except Exception as e:
            errors.append(rule["path"] + ": " + str(e))
            try:
                log("FEHLER: " + errors[-1])
            except OSError:
                break
    return "Gelöschte Aufnahmen: %d" % count + ("\n\n" + "\n".join(errors) if errors else "")

def configure_scheduler(data):
    global _daily_time
    _daily_time = data["daily_time"] if data["enabled"] and data["rules"] else None
    if _timer is not None:
        _timer.stop()
        if _daily_time is not None:
            _timer.start(1000, True)

def load_last_attempt():
    try:
        with open(STATE, encoding="utf-8") as f:
            value = json.load(f)["date"]
    except FileNotFoundError:
        return None
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("Ungültiges Datum der letzten automatischen Bereinigung")
    return value

def scheduled():
    global _last_attempt
    try:
        if _daily_time is None or _session is None:
            return
        now = time.localtime()
        today = time.strftime("%Y-%m-%d", now)
        if time.strftime("%H:%M", now) != _daily_time or (_last_attempt is not None and today <= _last_attempt):
            return
        # Re-read config only when due; a disabled or changed on-disk config
        # must never trigger deletion based on stale cached settings.
        data = engine.load_config(CONFIG)
        if not data["enabled"] or not data["rules"] or data["daily_time"] != _daily_time:
            configure_scheduler(data)
            return
        # Persist BEFORE accessing the recordings: at most one attempt per local
        # date, even after restart, time changes or a partial cleanup.
        _last_attempt = today
        engine.save_config(STATE, {"date": today})
        log("Automatische Tagesprüfung " + _daily_time)
        log(run(_session))
    except Exception as e:
        print("[RecordingCleanup] " + str(e))
    finally:
        if _timer is not None and _daily_time is not None:
            _timer.start(CLOCK_INTERVAL, True)

def session_start(reason, **kwargs):
    global _session, _timer, _daily_time, _last_attempt
    if reason == 0 and kwargs.get("session") is not None:
        if _timer is not None:
            _timer.stop()
        _session = kwargs["session"]
        _timer = eTimer()
        _timer.callback.append(scheduled)
        _daily_time = None
        try:
            _last_attempt = load_last_attempt()
            configure_scheduler(engine.load_config(CONFIG))
        except Exception as e:
            # Unknown or corrupt persistent state must not permit deletion.
            _last_attempt = "9999-12-31"
            print("[RecordingCleanup] " + str(e))
    elif reason == 1:
        if _timer is not None:
            _timer.stop()
        _timer = None
        _session = None
        _daily_time = None
        _last_attempt = None

def dimensions():
    w = min(1100, max(600, int(getDesktop(0).size().width() * .82)))
    h = min(650, max(410, int(getDesktop(0).size().height() * .78)))
    return w, h

def skin_for(name, scroll=False):
    w, h = dimensions()
    item = "body" if scroll else "list"
    return """<screen name="%s" position="center,center" size="%d,%d" title="%s">
        <widget name="header" position="20,12" size="%d,55" font="Regular;23" />
        <widget name="%s" position="20,78" size="%d,%d" %s />
        <widget name="footer" position="20,%d" size="%d,55" font="Regular;20" />
        </screen>""" % (name, w, h, NAME, w-40, item, w-40, h-150,
                         'font="Regular;20"' if scroll else 'scrollbarMode="showOnDemand"', h-60, w-40)

class Report(Screen):
    def __init__(self, session, title, report):
        self.skin = skin_for("RecordingCleanupReport", True)
        Screen.__init__(self, session)
        self.setTitle(title)
        self["header"] = Label(title)
        self["body"] = ScrollLabel(report or "Keine Einträge.")
        self["footer"] = Label("OK / EXIT: Schließen   Hoch / Runter: Blättern")
        self["actions"] = ActionMap(["OkCancelActions", "DirectionActions"], {
            "ok": self.close, "cancel": self.close, "up": self["body"].pageUp,
            "down": self["body"].pageDown, "left": self["body"].pageUp,
            "right": self["body"].pageDown}, -1)

class FolderBrowser(Screen):
    """Read-only folder picker, confined to canonical paths under /media."""
    def __init__(self, session, start):
        self.skin = skin_for("RecordingCleanupFolderBrowser")
        Screen.__init__(self, session)
        self.setTitle("Aufnahmeordner auswählen")
        self["header"] = Label("")
        self["list"] = MenuList([])
        self["footer"] = Label("OK: Öffnen | GRÜN: Diesen Ordner wählen | BLAU: Pfad eingeben | EXIT: Abbrechen")
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "DirectionActions"], {
            "up": self["list"].up, "down": self["list"].down,
            "left": self["list"].pageUp, "right": self["list"].pageDown,
            "ok": self.enter, "green": self.select, "blue": self.manual,
            "red": self.close, "cancel": self.close}, -1)
        self.root = os.path.realpath(BROWSE_ROOT)
        self.current = self.start_folder(start)
        self.entries = []
        self.refresh()

    def inside(self, path):
        return path == self.root or path.startswith(self.root.rstrip("/") + "/")

    def start_folder(self, start):
        path = os.path.normpath(start)
        while path == self.root or path.startswith(self.root + "/"):
            real = os.path.realpath(path)
            if self.inside(real) and os.path.isdir(real):
                return real
            parent = os.path.dirname(path)
            if parent == path:
                break
            path = parent
        return self.root

    def refresh(self):
        rows = []
        self.entries = []
        if self.current != self.root:
            parent = os.path.dirname(self.current)
            if self.inside(parent):
                rows.append("..  (übergeordneter Ordner)")
                self.entries.append(parent)
        try:
            if not self.inside(os.path.realpath(self.current)):
                raise OSError("Ordner nicht mehr unter /media")
            with os.scandir(self.current) as items:
                dirs = []
                for item in items:
                    if item.name.startswith(".") or item.name == "lost+found":
                        continue
                    try:
                        # Only permit aliases that resolve inside the storage tree.
                        resolved = os.path.realpath(item.path)
                        if self.inside(resolved) and resolved != self.current and item.is_dir():
                            dirs.append((item.name, resolved))
                    except OSError:
                        continue
                for name, resolved in sorted(dirs, key=lambda x: (x[0].casefold(), x[0])):
                    self.entries.append(resolved)
                    rows.append("▸  " + name)
            self["header"].setText(self.current)
        except OSError as e:
            self["header"].setText(self.current + " – nicht lesbar: " + str(e))
        self["list"].setList(rows or ["Keine Unterordner"])
        if self["list"].instance is not None:
            self["list"].moveToIndex(0)

    def enter(self):
        index = self["list"].getSelectedIndex() or 0
        if not 0 <= index < len(self.entries):
            return
        path = os.path.realpath(self.entries[index])
        if self.inside(path) and os.path.isdir(path):
            self.current = path
            self.refresh()
        else:
            self.session.open(MessageBox, "Ordner nicht mehr verfügbar.", MessageBox.TYPE_ERROR)
            self.refresh()

    def select(self):
        self.accept(self.current)

    def accept(self, path):
        try:
            real = os.path.realpath(path.strip())
            if not self.inside(real) or real == self.root or not os.path.isdir(real):
                raise ValueError("Bitte einen vorhandenen Aufnahme-Unterordner auswählen.")
            # This is read-only. Same validation is repeated when the rule is saved.
            engine.mount_identity(real)
            self.close(real)
        except Exception as e:
            self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)

    def manual(self):
        self.session.openWithCallback(self.manual_result, VirtualKeyBoard,
                                      title="Aufnahmeordner", text=self.current)

    def manual_result(self, value):
        if value is not None:
            self.accept(value)

class RuleEditor(Screen):
    def __init__(self, session, rule=None):
        self.skin = skin_for("RecordingCleanupRule")
        Screen.__init__(self, session)
        self.setTitle("Aufbewahrungsregel")
        self.original = rule
        self.rule = dict(rule) if rule else dict(path="/media/usb/movie/", mode="count", count=5, days=30)
        self["header"] = Label("OK: Ordner auswählen oder Feld ändern.")
        self["list"] = MenuList([])
        self["footer"] = Label("GRÜN: Speichern    ROT / EXIT: Abbrechen")
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "DirectionActions"], {
            "up": self["list"].up, "down": self["list"].down,
            "left": self["list"].pageUp, "right": self["list"].pageDown,
            "ok": self.edit, "green": self.save, "red": self.close, "cancel": self.close}, -1)
        self.refresh()

    def refresh(self):
        index = self["list"].getSelectedIndex() or 0
        r = self.rule
        self["list"].setList(["Ordner: " + r["path"], "Regel: " + MODES[r["mode"]],
                              "Anzahl: " + str(r["count"]), "Alter (Tage): " + str(r["days"])])
        if self["list"].instance is not None:
            self["list"].moveToIndex(index)

    def edit(self):
        i = self["list"].getSelectedIndex() or 0
        if i == 0:
            self.session.openWithCallback(lambda value: self.value_changed("path", value),
                                          FolderBrowser, self.rule["path"])
        elif i == 1:
            self.session.openWithCallback(self.mode_changed, ChoiceBox, title="Regeltyp",
                                          list=[(v, k) for k, v in MODES.items()])
        else:
            key = {2: "count", 3: "days"}.get(i)
            if key:
                self.session.openWithCallback(lambda value: self.value_changed(key, value),
                                              VirtualKeyBoard, title="Wert (1–9999)",
                                              text=str(self.rule[key]))

    def mode_changed(self, choice):
        if choice:
            self.rule["mode"] = choice[1]
            self.refresh()

    def value_changed(self, key, value):
        if value is None:
            return
        try:
            if key == "path":
                self.rule[key] = value.strip()
            else:
                number = int(value)
                if not 1 <= number <= 9999:
                    raise ValueError()
                self.rule[key] = number
            self.refresh()
        except ValueError:
            self.session.open(MessageBox, "Bitte eine Zahl von 1 bis 9999 eingeben.", MessageBox.TYPE_ERROR)

    def save(self):
        try:
            r = engine.new_rule(self.rule["path"], self.rule["mode"], self.rule["count"], self.rule["days"])
            if self.original and r["path"] == self.original["path"] and r["uuid"] != self.original["uuid"]:
                raise ValueError("Festplatte gewechselt. Alte Regel entfernen und bewusst neu anlegen.")
            self.close(r)
        except Exception as e:
            self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)

class Main(Screen):
    def __init__(self, session):
        self.skin = skin_for("RecordingCleanupMain")
        Screen.__init__(self, session)
        self.setTitle(NAME + " " + VERSION)
        self["header"] = Label("")
        self["list"] = MenuList([])
        self["footer"] = Label("GRÜN: Hinzufügen   GELB: Vorschau   BLAU: Optionen   ROT: Regel entfernen")
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "MenuActions", "DirectionActions"], {
            "up": self["list"].up, "down": self["list"].down,
            "left": self["list"].pageUp, "right": self["list"].pageDown,
            "ok": self.edit, "cancel": self.close, "green": self.add,
            "red": self.remove, "yellow": self.preview, "blue": self.options,
            "menu": self.options}, -1)
        self.data = None
        self.previewed = False
        try:
            self.data = engine.load_config(CONFIG)
        except Exception as e:
            self["header"].setText("Konfiguration ungültig – keine Löschung: " + str(e))
        self.refresh()

    def refresh(self):
        if self.data is None:
            return
        status = "AN – echte Löschungen!" if self.data["enabled"] else "AUS – nur Vorschau"
        n = len(self.data["rules"])
        self["header"].setText("Automatik: " + status + " | täglich " + self.data["daily_time"]
                               + " Uhr | " + str(n) + (" Regel" if n == 1 else " Regeln"))
        rows = []
        for r in self.data["rules"]:
            value = ("%d Folgen" % r["count"] if r["mode"] == "count" else "%d Tage" % r["days"]
                     if r["mode"] == "age" else "%d Folgen / %d Tage" % (r["count"], r["days"]))
            rows.append(r["path"] + "  |  " + value)
        self["list"].setList(rows or ["Keine Regeln – mit GRÜN hinzufügen."])

    def selected(self):
        if not self.data or not self.data["rules"]:
            return None
        return self["list"].getSelectedIndex() or 0

    def commit(self, data, invalidate=True):
        try:
            engine.save_config(CONFIG, data)
            self.data = data
            configure_scheduler(data)
            if invalidate:
                self.previewed = False
            self.refresh()
        except Exception as e:
            self.session.open(MessageBox, "Speichern fehlgeschlagen: " + str(e), MessageBox.TYPE_ERROR)

    def add(self):
        if self.data is None or len(self.data["rules"]) >= engine.MAX_RULES:
            return
        self.session.openWithCallback(lambda r: self.rule_saved(None, r), RuleEditor)

    def edit(self):
        i = self.selected()
        if i is not None:
            self.session.openWithCallback(lambda r: self.rule_saved(i, r), RuleEditor, self.data["rules"][i])

    def rule_saved(self, i, rule):
        if rule is None:
            return
        rules = list(self.data["rules"])
        if any(r["path"] == rule["path"] for j, r in enumerate(rules) if j != i):
            self.session.open(MessageBox, "Für diesen Ordner existiert bereits eine Regel.", MessageBox.TYPE_ERROR)
            return
        if i is None:
            rules.append(rule)
        else:
            rules[i] = rule
        # Any rule modification requires fresh preview and explicit enable.
        self.commit(dict(self.data, enabled=False, rules=rules))

    def remove(self):
        i = self.selected()
        if i is not None:
            self.session.openWithCallback(lambda yes: self.remove_confirmed(i, yes), MessageBox,
                                          "Regel entfernen? Aufnahmen bleiben erhalten.", MessageBox.TYPE_YESNO, default=False)

    def remove_confirmed(self, i, yes):
        if yes:
            rules = list(self.data["rules"])
            del rules[i]
            self.commit(dict(self.data, enabled=False, rules=rules))

    def preview(self):
        if not self.data or not self.data["rules"]:
            return
        lines = ["SIMULATION – keine Dateien werden verändert.", "Sicherheitsfenster: 1 Stunde.", ""]
        success = True
        for r in self.data["rules"]:
            try:
                total, candidates = engine.scan(r)
                lines.append(r["path"])
                lines.append("%d %s, %d Löschkandidaten:" % (total, "Aufnahme" if total == 1 else "Aufnahmen", len(candidates)))
                for rec in candidates:
                    lines.append("  " + rec.name)
                lines.append("")
            except Exception as e:
                success = False
                lines.append("FEHLER " + r["path"] + ": " + str(e))
        self.previewed = success
        self.session.open(Report, "Löschvorschau", "\n".join(lines))

    def options(self):
        if self.data is None:
            return
        choices = [("Automatik ausschalten" if self.data["enabled"] else "Automatik einschalten", "toggle"),
                   ("Uhrzeit der Automatik: " + self.data["daily_time"], "time"),
                   ("Einmalig bereinigen (endgültig)", "run"), ("Protokoll anzeigen", "log")]
        self.session.openWithCallback(self.option_selected, ChoiceBox, title="Optionen", list=choices)

    def option_selected(self, choice):
        if not choice:
            return
        action = choice[1]
        if action == "time":
            self.session.openWithCallback(self.time_changed, VirtualKeyBoard,
                                          title="Tägliche Bereinigung (HH:MM)", text=self.data["daily_time"])
            return
        if action == "log":
            try:
                with open(LOG, encoding="utf-8") as f:
                    report = f.read()[-30000:]
            except FileNotFoundError:
                report = "Noch kein Protokoll vorhanden."
            except OSError as e:
                report = str(e)
            self.session.open(Report, "Protokoll", report)
            return
        if action == "toggle" and self.data["enabled"]:
            self.commit(dict(self.data, enabled=False))
            return
        if not self.data["rules"] or not self.previewed:
            self.session.open(MessageBox, "Bitte zuerst die aktuelle Löschvorschau (GELB) prüfen.", MessageBox.TYPE_INFO)
            return
        prompt = ("Automatik aktivieren? Sie prüft täglich um " + self.data["daily_time"] + " Uhr. "
                  "Betroffene Aufnahmen werden ENDGÜLTIG gelöscht." if action == "toggle" else
                  "Jetzt anhand der Regeln ENDGÜLTIG löschen? Die Kandidaten werden erneut geprüft.")
        self.session.openWithCallback(lambda yes: self.confirm_action(action, yes), MessageBox,
                                      prompt, MessageBox.TYPE_YESNO, default=False)

    def time_changed(self, value):
        if value is None:
            return
        try:
            value = engine.validate_daily_time(value.strip())
        except (ValueError, AttributeError) as e:
            self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)
            return
        self.commit(dict(self.data, daily_time=value), invalidate=False)

    def confirm_action(self, action, yes):
        if not yes:
            return
        if action == "toggle":
            self.commit(dict(self.data, enabled=True))
        elif action == "run":
            try:
                result = run(self.session)
                self.previewed = False
                self.session.open(Report, "Bereinigung", result)
            except Exception as e:
                self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)

def main(session, **kwargs):
    session.open(Main)

def Plugins(**kwargs):
    return [PluginDescriptor(name=NAME, description="Aufnahmen nach Anzahl oder Alter aufräumen",
                             where=PluginDescriptor.WHERE_PLUGINMENU, fnc=main),
            PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART, fnc=session_start)]
