# RecordingCleanup – Projektkontext und Arbeitsanweisungen

Stand: 23.12.2026 · aktuelle Entwicklungsversion: **1.0.2**

## Ziel

Eigenständiges Enigma2-Plugin für OpenATV 8.0.1 (Python 3) auf einer Vu+ Uno 4K. Ziel ist eine automatische Aufbewahrungsregel pro Aufnahmeverzeichnis, insbesondere bei täglich oder regelmäßig aufgenommenen Sendungen: nur die neuesten X Aufnahmen behalten, ältere entfernen. Optional gibt es altersbasierte Regeln und die Kombination aus Anzahl ODER Alter.

Anlass war das früher unter VTi verwendete AutoShredder-Plugin. Für OpenATV 8.0.1 wurde im bisherigen Gespräch kein passender Python-3-Port mit der gewünschten Funktion verifiziert. RecordingCleanup ist eine eigene Implementierung und kein Port oder Nachbau des VTi-Quellcodes.

## Zielsystem und Nutzerwünsche

- Receiver: Vu+ Uno 4K, OpenATV 8.0.1, Enigma2, Python 3; Hostname `vuuno4k`.
- Aufnahmedisk ist auf der Box unter `/media/usb` gemountet; Aufnahmebasis `/media/usb/movie/`. Keine anderen Festplatten oder Freigaben als Ziel annehmen.
- Bedienoberfläche auf Deutsch, vollständig mit der Fernbedienung bedienbar.
- Keine unnötigen Spin-ups der Festplatte: tägliche Automatik zur konfigurierbaren lokalen Uhrzeit, Standard 02:00.
- Schritte am Receiver einzeln mit dem Nutzer abstimmen; keine Installation, Neustarts oder echten Löschtests ohne ausdrückliche Abstimmung. Fakten vor Aussagen prüfen.
- Lokaler Projektpfad des Nutzers: `/Users/chris/python/RecordingCleanup`.

## Versionshistorie und bisheriger Teststand

| Version | Änderungen | Bestätigter Stand |
| --- | --- | --- |
| 1.0.0 | Regeln pro Ordner, Anzahl/Alter/ODER, Vorschau, manuelle Bereinigung, stündliche Automatik, Sicherheitsprüfungen. | IPK vom Nutzer installiert; Plugin in Enigma2 geöffnet. |
| 1.0.1 | Visueller Ordnerbrowser unter /media, alternativ manuelle Eingabe. | IPK installiert, Browser funktioniert, Regel gespeichert und Vorschau auf echter Box geöffnet. |
| 1.0.2 | Stündliche HDD-Prüfung durch tägliche Prüfung zur konfigurierbaren Uhrzeit ersetzt. Standard 02:00. Persistenter Kalendertagsstatus verhindert doppelte automatische Laufversuche. Bestehende Regeln werden übernommen. | 23 lokale Tests erfolgreich; IPK gebaut und geprüft. Installation und Praxistest auf der Box noch nicht bestätigt. |

Letzter bestätigter Zustand auf der Box: Version 1.0.1; Automatik AUS. Eine Regel für `/media/usb/movie/_Hamburg Journal`, fünf neueste Folgen behalten. Vorschau erkannte eine Aufnahme und null Löschkandidaten. Das ist bei einer Aufbewahrungsgrenze von fünf korrekt. Die tatsächliche Auswahl älterer Folgen auf dem Receiver und echte Löschung wurden noch nicht bestätigt.

## Technische Struktur

- `src/RecordingCleanup/engine.py`: Validierung und atomare JSON-Speicherung, Mount- und UUID-Prüfung, Ermittlung/Sichtung/Entfernung von Aufnahmedateien und Schutzmaßnahmen. Keine Enigma2-Importe.
- `src/RecordingCleanup/plugin.py`: Enigma2-Screens, Ordnerbrowser, Regelverwaltung, Vorschau, Scheduler, Aktivitätsprüfung und Logging.
- `src/RecordingCleanup/__init__.py`: Plugin-Paket.
- `tests/test_engine.py`: Tests der Retention und Dateisystemlogik mit temporären Daten.
- `tests/test_ui_mock.py`: Enigma2-Komponenten-Mocks, UI- und Scheduler-Tests.
- `packaging/control`: IPK-Paketmetadaten.
- IPK im Projektstamm: freigegebener Entwicklungsstand 1.0.2, Architektur all, Paketname `enigma2-plugin-extensions-recordingcleanup`.
- `releases/`: bisher ausgelieferte Original-ZIP-Releases 1.0.0, 1.0.1 und 1.0.2 (jeweils IPK, Quellcode, Tests und Dokumentation).
- `README.md`: Bedienungs-, Installations- und Sicherheitshinweise.
- `SHA256SUMS.txt`: Integritätsprüfung der Projektdateien.

## Sicherheitsanforderungen (bei Änderungen beibehalten)

- Neuinstallation mit deaktivierter Automatik. Nur nach erfolgreicher Vorschau und expliziter Bestätigung aktivieren. Regeländerungen deaktivieren die Automatik; Uhrzeitänderungen allein nicht.
- Vorschau verändert keine Aufnahmedateien. Regel entfernen löscht keine Aufnahmen.
- Nur explizit gewählte kanonische Unterordner einer lokal gemounteten ext2/3/4-, XFS- oder Btrfs-Platte unter /media. UUID und Mount-Zugehörigkeit vor Zugriff/Löschung prüfen. Kein Mount-Stammverzeichnis, keine Netzwerkfreigabe, keine rekursive Löschung.
- Nur reguläre direkte .ts-Aufnahmen; passende Begleitdateien (.ts.meta, .ts.ap, .ts.sc, .ts.cuts, .eit, .txt) und .ts.001 usw. exakt zuordnen. Fremddateien, Symlinks und Hardlinks nicht löschen.
- Aufnahmebeginn aus plausibler .ts.meta-Zeile 4, sonst mtime. Geänderte Dateien (mtime/ctime) innerhalb der letzten Stunde schützen. Das Sicherheitsfenster ist keine Prüf-Frequenz.
- Keine Bereinigung während von Enigma2 gemeldeter Aufnahme oder dateibasierter Wiedergabe. /proc-Dateideskriptoren und Dateifingerabdrücke kontrollieren. Fehler konservativ behandeln.
- Täglicher Scheduler: alle 30 Sekunden ausschließlich lokale Uhrzeit im RAM prüfen; nur in der eingestellten Minute bei aktivierter Automatik und vorhandenen Regeln auf Aufnahmen zugreifen. Vor Lauf Datum persistieren, maximal ein automatischer Versuch pro lokalem Kalendertag, auch nach Neustart oder Zeitumstellung. Keine Nachholversuche im Deep Standby, bei verpasster Uhrzeit oder aktiver Aufnahme. Manuelle Vorschau/Bereinigung bleiben davon unabhängig.
- Löschungen sind endgültig (kein Papierkorb), Schutz ist nicht transaktional. Bei Fehler kann ein teilgelöschter Dateisatz zurückbleiben. Tests ausschließlich an temporären oder gesicherten/unwichtigen Aufnahmen durchführen.
- Keine unnötigen Hintergrundzugriffe auf die Aufnahmeplatte, auch nicht zur Ermittlung des Mounts.
- Einstellungen von installierten Versionen migrieren statt überschreiben. Paketname für Upgrade unverändert lassen. Keine Installationsskripte mit Löschung oder automatischem Neustart.

## Receiver-Pfade

- Plugin: `/usr/lib/enigma2/python/Plugins/Extensions/RecordingCleanup/`
- Regeln und Einstellungen: `/etc/enigma2/recordingcleanup.json` (enabled, rules, daily_time; Altversionen ohne daily_time werden mit 02:00 geladen).
- Laufstatus: `/etc/enigma2/recordingcleanup-last-run.json` (date)
- Protokoll: `/etc/enigma2/recordingcleanup.log` (Rotation 256 KiB, Vorgänger .old).
- Konfiguration und Zustand der tatsächlichen Box sind nicht in diesem Projektarchiv enthalten. Keine UUIDs oder Konfigurationsdateien erfinden.

## Tests und Weiterentwicklung

- Tests: `python3 -m unittest discover -s tests -v`.
- Linux-Testumgebung verwenden, da die Mount-Prüfung und Schutzlogik /proc und Linux-Dateisystemsemantik verwenden. Der Mac ist der Entwicklungs-/Ablageort, nicht das Zielsystem.
- Lokale Tests sind kein Ersatz für Enigma2-Tests auf echter Hardware. Neue Enigma2-APIs gegen öffentliche OpenATV-Quellen und die tatsächliche installierte Version prüfen.
- Für Updates Versionsnummer in plugin.py, packaging/control und Dokumentation konsistent erhöhen; IPK in identischem Format mit unverändertem Paketnamen erstellen; Prüfsummen und Release-Dokumentation aktualisieren.
- Referenzen: https://github.com/openatv/enigma2 ; https://wiki.vuplus-support.org/index.php?title=AutoShredder (historischer Kontext, nicht Codebasis).

## Nächster sinnvoller Schritt

Version 1.0.2 per OpenWebif als Upgrade installieren, dann Enigma2-GUI neu starten wenn keine Aufnahme läuft. Prüfen, ob die bisherige Regel und tägliche Standardzeit 02:00 angezeigt werden und die Uhrzeit gespeichert werden kann. Automatik zunächst deaktiviert lassen; danach Vorschau mit einem Ordner mit mehr als fünf älteren Aufnahmen validieren. Erst nach geprüfter Vorschau und gesicherten Testaufnahmen einen echten Lauf erproben. Den Installations- und Teststatus hier fortschreiben.
