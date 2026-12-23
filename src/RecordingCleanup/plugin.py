"""Enigma2 UI and scheduling for RecordingCleanup 1.0.1."""
import os
import time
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
VERSION = "1.0.1"
CONFIG = "/etc/enigma2/recordingcleanup.json"
LOG = "/etc/enigma2/recordingcleanup.log"
INITIAL_DELAY = 5 * 60 * 1000
INTERVAL = 60 * 60 * 1000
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

def scheduled():
    try:
        data = engine.load_config(CONFIG)
        if data["enabled"]:
            log(run(_session))
    except Exception as e:
        print("[RecordingCleanup] " + str(e))
    finally:
        if _timer is not None:
            _timer.start(INTERVAL, True)

def session_start(reason, **kwargs):
    global _session, _timer
    if reason == 0 and kwargs.get("session") is not None:
        if _timer is not None:
            _timer.stop()
        _session = kwargs["session"]
        _timer = eTimer()
        _timer.callback.append(scheduled)
        _timer.start(INITIAL_DELAY, True)
    elif reason == 1:
        if _timer is not None:
            _timer.stop()
        _timer = None
        _session = None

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
        self["header"].setText("Automatik: " + status + " | " + str(len(self.data["rules"])) + " Regeln")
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
        self.commit({"enabled": False, "rules": rules})

    def remove(self):
        i = self.selected()
        if i is not None:
            self.session.openWithCallback(lambda yes: self.remove_confirmed(i, yes), MessageBox,
                                          "Regel entfernen? Aufnahmen bleiben erhalten.", MessageBox.TYPE_YESNO, default=False)

    def remove_confirmed(self, i, yes):
        if yes:
            rules = list(self.data["rules"])
            del rules[i]
            self.commit({"enabled": False, "rules": rules})

    def preview(self):
        if not self.data or not self.data["rules"]:
            return
        lines = ["SIMULATION – keine Dateien werden verändert.", "Sicherheitsfenster: 1 Stunde.", ""]
        success = True
        for r in self.data["rules"]:
            try:
                total, candidates = engine.scan(r)
                lines.append(r["path"])
                lines.append("%d Aufnahmen, %d Löschkandidaten:" % (total, len(candidates)))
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
                   ("Einmalig bereinigen (endgültig)", "run"), ("Protokoll anzeigen", "log")]
        self.session.openWithCallback(self.option_selected, ChoiceBox, title="Optionen", list=choices)

    def option_selected(self, choice):
        if not choice:
            return
        action = choice[1]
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
            self.commit({"enabled": False, "rules": self.data["rules"]})
            return
        if not self.data["rules"] or not self.previewed:
            self.session.open(MessageBox, "Bitte zuerst die aktuelle Löschvorschau (GELB) prüfen.", MessageBox.TYPE_INFO)
            return
        prompt = ("Automatik aktivieren? Sie prüft nach Enigma2-Start und danach stündlich. "
                  "Betroffene Aufnahmen werden ENDGÜLTIG gelöscht." if action == "toggle" else
                  "Jetzt anhand der Regeln ENDGÜLTIG löschen? Die Kandidaten werden erneut geprüft.")
        self.session.openWithCallback(lambda yes: self.confirm_action(action, yes), MessageBox,
                                      prompt, MessageBox.TYPE_YESNO, default=False)

    def confirm_action(self, action, yes):
        if not yes:
            return
        if action == "toggle":
            self.commit({"enabled": True, "rules": self.data["rules"]})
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
