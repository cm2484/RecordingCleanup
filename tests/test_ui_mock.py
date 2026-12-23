"""UI wiring smoke test using mock Enigma2 components, not receiver runtime."""
import os
import sys
import types
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

class Widget:
    def __init__(self, value=None, *args, **kwargs):
        self.value = value
        self.instance = None
    def setList(self, value): self.value = value
    def setText(self, value): self.value = value
    def getSelectedIndex(self): return None
    def moveToIndex(self, i): pass
    def up(self): pass
    def down(self): pass
    def pageUp(self): pass
    def pageDown(self): pass

class Screen(dict):
    def __init__(self, session): self.session = session
    def setTitle(self, title): self.title = title
    def close(self, *args): self.result = args

class Timer:
    def __init__(self): self.callback = []; self.delay = None
    def start(self, delay, once): self.delay = delay
    def stop(self): self.delay = None

class Descriptor:
    WHERE_PLUGINMENU = 1
    WHERE_SESSIONSTART = 2
    def __init__(self, **kw): self.__dict__.update(kw)

def desktop():
    return types.SimpleNamespace(size=lambda: types.SimpleNamespace(width=lambda: 1280, height=lambda: 720))

def mod(name, **kwargs):
    m = types.ModuleType(name)
    m.__dict__.update(kwargs)
    return m

stubs = {"enigma": mod("enigma", eTimer=Timer, getDesktop=lambda n:desktop()),
         "Plugins.Plugin": mod("Plugins.Plugin", PluginDescriptor=Descriptor),
         "Screens.Screen": mod("Screens.Screen", Screen=Screen),
         "Screens.MessageBox": mod("Screens.MessageBox", MessageBox=Widget),
         "Screens.ChoiceBox": mod("Screens.ChoiceBox", ChoiceBox=Widget),
         "Screens.VirtualKeyBoard": mod("Screens.VirtualKeyBoard", VirtualKeyBoard=Widget),
         "Components.ActionMap": mod("Components.ActionMap", ActionMap=Widget),
         "Components.MenuList": mod("Components.MenuList", MenuList=Widget),
         "Components.Label": mod("Components.Label", Label=Widget),
         "Components.ScrollLabel": mod("Components.ScrollLabel", ScrollLabel=Widget)}

with patch.dict(sys.modules, stubs):
    from RecordingCleanup import plugin

class UISmoke(unittest.TestCase):
    def test_screens_parse_and_default_off(self):
        with tempfile.TemporaryDirectory() as d, patch.object(plugin, "CONFIG", d + "/config.json"):
            main = plugin.Main(None)
            self.assertFalse(main.data["enabled"])
            for screen in (main, plugin.RuleEditor(None), plugin.Report(None, "Report", "Text")):
                ElementTree.fromstring(screen.skin)
    def test_folder_browser(self):
        with tempfile.TemporaryDirectory() as d, patch.object(plugin, "BROWSE_ROOT", d):
            root = Path(d)
            (root / "movie" / "Serie").mkdir(parents=True)
            (root / "movie" / ".hidden").mkdir()
            (root / "movie" / "file.ts").write_text("test")
            (root / "movie" / "outside").symlink_to("/etc")
            screen = plugin.FolderBrowser(None, str(root / "movie" / "missing"))
            ElementTree.fromstring(screen.skin)
            self.assertEqual(screen.current, str(root / "movie"))
            self.assertEqual(screen.entries, [str(root), str(root / "movie" / "Serie")])
            screen["list"].getSelectedIndex = lambda: 1
            screen.enter()
            self.assertEqual(screen.current, str(root / "movie" / "Serie"))
            with patch.object(plugin.engine, "mount_identity", return_value=("uuid", 1)):
                screen.select()
            self.assertEqual(screen.result, (str(root / "movie" / "Serie"),))
            screen["list"].getSelectedIndex = lambda: 0
            screen.enter()
            self.assertEqual(screen.current, str(root / "movie"))
    def test_folder_browser_invalid_selection(self):
        with tempfile.TemporaryDirectory() as d, patch.object(plugin, "BROWSE_ROOT", d):
            session = types.SimpleNamespace(open=lambda *args: None)
            screen = plugin.FolderBrowser(session, "/etc")
            self.assertEqual(screen.current, d)
            # Rejected before mount_identity and never returns a selected path.
            with patch.object(plugin.engine, "mount_identity") as identity:
                plugin.MessageBox.TYPE_ERROR = 0
                screen.accept("/etc")
                screen.select()
                identity.assert_not_called()
            self.assertFalse(hasattr(screen, "result"))
    def test_rule_editor_opens_browser(self):
        opened = []
        session = types.SimpleNamespace(openWithCallback=lambda *args, **kw: opened.append(args))
        editor = plugin.RuleEditor(session)
        editor.edit()
        self.assertIs(opened[0][1], plugin.FolderBrowser)
        opened[0][0]("/media/usb/movie/Example")
        self.assertEqual(editor.rule["path"], "/media/usb/movie/Example")
    def test_scheduler(self):
        plugin.session_start(0, session=object())
        self.assertEqual(plugin._timer.delay, plugin.INITIAL_DELAY)
        plugin.session_start(1)
        self.assertIsNone(plugin._timer)
    def test_idle_protects_recording_and_playback(self):
        ref = types.SimpleNamespace(getPath=lambda: "/media/usb/movie/Test.ts")
        nav = types.SimpleNamespace(getRecordings=lambda: [1], getCurrentlyPlayingServiceReference=lambda: None)
        session = types.SimpleNamespace(nav=nav)
        self.assertFalse(plugin.idle(session))
        nav.getRecordings=lambda: []
        nav.getCurrentlyPlayingServiceReference=lambda: ref
        self.assertFalse(plugin.idle(session))
        nav.getCurrentlyPlayingServiceReference=lambda: None
        self.assertTrue(plugin.idle(session))

if __name__ == "__main__":
    unittest.main()
