# RecordingCleanup 1.0.2 – OpenATV / Enigma2

Eigenständiges, auf Python 3 basierendes Plugin für eine Vu+ Uno 4K. Zielsystem: OpenATV 8.0.1. Die Löschlogik ist lokal getestet, die Enigma2-Bedienoberfläche wurde mit Mock-Komponenten geprüft, nicht auf einem echten Receiver.

## Neu in Version 1.0.2

Tägliche Bereinigung zur konfigurierbaren lokalen Uhrzeit, standardmäßig 02:00 Uhr. BLAU > Optionen > Uhrzeit der Automatik öffnen und HH:MM eingeben; die Uhrzeit wird sofort gespeichert. Die bisherigen Regeln und der Zustand der Automatik bleiben beim Update erhalten. Keine stündliche Festplattenprüfung und kein Nachholen von verpassten Läufen. Das Sicherheitsfenster von einer Stunde für frisch veränderte Dateien bleibt unverändert.

Der Ordnerbrowser aus 1.0.1 bleibt verfügbar. OK öffnet den markierten Ordner, GRÜN wählt den aktuell geöffneten Ordner. BLAU öffnet alternativ die manuelle Pfadeingabe. Vor einem Update Automatik ggf. deaktivieren. Altes Paket nicht vorher deinstallieren.

## Installation / Update (optional, erst nach Sicherung)

1. Das IPK nach /tmp auf der Vu+ übertragen, z.B. per SCP von einem Mac:
   scp enigma2-plugin-extensions-recordingcleanup_1.0.2_all.ipk root@vuuno4k:/tmp/
2. Auf der Vu+ per SSH installieren:
   opkg install /tmp/enigma2-plugin-extensions-recordingcleanup_1.0.2_all.ipk
3. Wenn keine Aufnahme läuft: Enigma2-GUI über das TV-Menü neu starten.
4. Unter Erweiterungen RecordingCleanup öffnen. Bei einer Erstinstallation ist die Automatik standardmäßig **aus**. Beim Update bleibt der bisherige Zustand erhalten.

Keine Dateien werden bei Installation oder im Vorschau-Modus gelöscht. Kein automatischer GUI-Neustart durch das Paket. Es gibt keine Installationsskripte.

## Bedienung

- GRÜN: Regel hinzufügen. OK auf dem Ordnerfeld öffnet den Browser, auf den übrigen Feldern die Typauswahl oder Bildschirmtastatur.
- Ordner: Zum gewünschten vorhandenen Serien-Unterordner navigieren, ihn mit OK betreten und GRÜN wählen. /media/usb/movie/ ist nur ein Vorschlag, kein bestätigter Pfad. Symlinks werden beim Anlegen aufgelöst.
- Regeltyp: Neueste X behalten, älter als X Tage, oder beide Kriterien (ODER: ein Treffer genügt).
- Anzahl / Tage: 1–9999, getrennte Werte. Standard: 5 Folgen oder 30 Tage.
- GRÜN speichert die Regel. ROT im Hauptmenü entfernt die Regel nach Bestätigung, nicht ihre Dateien.
- GELB: Vorschau der aktuellen Löschkandidaten (rein lesend). Prüfe insbesondere Ordner und Anzahl.
- BLAU: Optionen. Nach erfolgreicher Vorschau kann man einmalig endgültig bereinigen oder die Automatik ausdrücklich einschalten. Beide Optionen verlangen eine zusätzliche Bestätigung.
- Jede Regeländerung schaltet die Automatik wieder ab; sie muss erneut nach Vorschau aktiviert werden.
- Die Automatik prüft einmal pro lokalem Kalendertag in der konfigurierten Minute, auch im normalen Standby (interner Uhrzeittimer im RAM, Prüfung alle 30 Sekunden, kein Zugriff auf die Aufnahme-HDD außerhalb des geplanten Laufs). Mit ausgeschalteter Automatik läuft kein Uhrzeittimer.
- Ein Lauf, der wegen einer aktiven Aufnahme/Wiedergabe, Deep Standby, ausgeschalteter Box oder fehlender Uhrzeit bei der Sommerzeitumstellung ausfällt, wird nicht nachgeholt. Bei wiederholter Stunde im Herbst oder einem Neustart wird der automatische Lauf am selben Datum nicht wiederholt. Ein manuell gestarteter Lauf oder eine manuelle Vorschau ist davon unabhängig.
- Die letzte automatische Prüfung wird vor dem Zugriff auf die Aufnahme-HDD in /etc/enigma2 gespeichert. Wenn dieser Status nicht geschrieben werden kann, findet keine automatische Löschung statt. Ein ungültiger Status blockiert den Scheduler aus Sicherheitsgründen.
- BLAU > Protokoll anzeigen zeigt die letzten Meldungen.

## Sicherheit und Einschränkungen

- Nur direkte .ts-Aufnahmen in explizit definierten Ordnern; keine rekursive Suche. Segmentdateien .ts.001 usw. werden dem jeweiligen Hauptfilm zugeordnet.
- Zählt keine .eit-, .meta-, .ap-, .sc-, .cuts-, .txt-Dateien als Folgen; löscht zugehörige Begleitdateien nur bei exaktem Namen.
- Benutzt wenn plausibel den Aufnahmestart aus der .meta-Datei, sonst den Änderungszeitpunkt der TS-Datei. Geänderte Dateien (mtime/ctime) innerhalb der letzten Stunde werden nicht gelöscht.
- Es wird nur eine lokal eingehängte, anhand der Dateisystem-UUID identifizierte ext2/3/4-, XFS- oder Btrfs-Festplatte unter /media akzeptiert. Mount-Wurzel und Netzwerkfreigaben sind absichtlich ausgeschlossen. Fehlende UUID, falsche UUID, geändertes Mountziel oder ungültige Regel blockieren die Bereinigung.
- Keine Bereinigung während von Enigma2 gemeldeter Aufnahmen oder Dateiwiedergaben/Streams. Zusätzlich werden die Dateifingerabdrücke und /proc-Dateideskriptoren überprüft. Diese Schutzmaßnahmen reduzieren Risiken, sind aber keine transaktionale Sperre gegen alle externen Prozesse.
- Symlinks, Hardlinks und ungewöhnliche Dateisätze werden nicht gelöscht. Andere Dateiformate werden nicht bearbeitet.
- Es handelt sich bei bestätigter Bereinigung um **endgültige** Löschungen (kein Papierkorb). Bei einem Fehler kann ein teilweise entfernter Dateisatz zurückbleiben. Keine Wiederherstellungsfunktion. Vor der ersten echten Löschung eine Sicherung anlegen. Nicht an unersetzlichen Aufnahmen erproben.
- Die Dateisystemprüfung läuft synchron in der Enigma2-Hauptschleife. Für große Ordner kann die GUI kurzzeitig reagieren wie bei einem Dateisystemzugriff. Zunächst kleine Testordner verwenden.

## Dateien auf dem Receiver

- Plugin: /usr/lib/enigma2/python/Plugins/Extensions/RecordingCleanup/
- Regeln: /etc/enigma2/recordingcleanup.json
- Letzter automatischer Laufversuch: /etc/enigma2/recordingcleanup-last-run.json (interner Speicher)
- Protokoll: /etc/enigma2/recordingcleanup.log (Rotation bei 256 KiB)
- Vorgängerversion des Protokolls: /etc/enigma2/recordingcleanup.log.old

## Deinstallation

Vor dem Entfernen die Automatik über die GUI ausschalten. Dann (keine laufende Aufnahme):
  opkg remove enigma2-plugin-extensions-recordingcleanup
Anschließend Enigma2-GUI neu starten. Regeln und Logs bleiben absichtlich erhalten. Bei einer Neuinstallation ggf. vorher kontrollieren, dass die alte Konfiguration nicht mehr aktiviert ist.

## Quellcode & Tests

src/RecordingCleanup/engine.py – reine Dateisystem- und Aufbewahrungslogik
src/RecordingCleanup/plugin.py – Enigma2-Maske und Scheduler
tests/ – 23 lokale Tests mit temporären Dateien und UI-Mocks
Testaufruf: python3 -m unittest discover -s tests -v

Enigma2-API-Referenzen (aktuelle öffentliche OpenATV-Quellen):
https://github.com/openatv/enigma2/blob/master/lib/python/StartEnigma.py
https://github.com/openatv/enigma2/blob/master/lib/python/Components/ConfigList.py
https://github.com/openatv/enigma2/blob/master/lib/service/servicedvb.cpp
Die genaue OpenATV-8.0.1-Laufzeit und das verwendete Skin müssen auf der Vu+ bestätigt werden.
