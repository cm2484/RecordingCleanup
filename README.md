# RecordingCleanup

**Enigma2-Plugin für OpenATV · Python 3 · Version 1.0.2**

Du nimmst jeden Abend das *Hamburg Journal* auf und möchtest nur die letzten fünf Folgen behalten? RecordingCleanup kann ältere Folgen automatisch löschen. Für jeden Aufnahmeordner legst du eine eigene Regel fest.

[**IPK herunterladen (1.0.2)**](https://github.com/cm2484/RecordingCleanup/releases/download/v1.0.2/enigma2-plugin-extensions-recordingcleanup_1.0.2_all.ipk) · [Alle Versionen](https://github.com/cm2484/RecordingCleanup/releases) · [Installation](#installation-und-update) · [Erste Regel](#die-fünf-neuesten-folgen-behalten) · [Automatik](#tägliche-automatik)

> [!WARNING]
> **Gelöschte Aufnahmen lassen sich nicht wiederherstellen.** Es gibt keinen Papierkorb. Sichere wichtige Aufnahmen und teste die Vorschau zuerst mit einem kleinen Ordner. Bei einer Erstinstallation ist die Automatik ausgeschaltet.

## Welche Regel passt zu dir?

| Du möchtest … | Regel | Was kommt in die Vorschau? |
| --- | --- | --- |
| die neuesten 5 Folgen behalten | Anzahl | Die sechstneueste Folge und alle älteren |
| Aufnahmen 30 Tage aufheben | Alter | Alle Aufnahmen, die mindestens 30 Tage alt sind |
| höchstens 5 Folgen behalten, keine davon 30 Tage oder älter | Anzahl **ODER** Alter | Jede Aufnahme, die eine der beiden Grenzen erreicht |

Bei **ODER** kann auch eine der fünf neuesten Folgen zur Löschung vorgeschlagen werden, wenn sie die Altersgrenze erreicht. Anzahl und Tage lassen sich getrennt von 1 bis 9999 einstellen. Voreingestellt sind 5 Folgen und 30 Tage.

## Installation und Update

Zielsystem ist eine **Vu+ Uno 4K mit OpenATV 8.0.1**. Sichere vor der Installation deine Daten. Bei einem Update bleiben Regeln und Automatikstatus erhalten. Schalte die Automatik vorher aus, wenn du die Regeln zunächst prüfen möchtest. Lass die alte Version installiert.

1. Lade das [IPK für Version 1.0.2](https://github.com/cm2484/RecordingCleanup/releases/download/v1.0.2/enigma2-plugin-extensions-recordingcleanup_1.0.2_all.ipk) herunter.
2. Öffne auf dem Mac ein Terminal im Downloadordner. Übertrage das Paket und melde dich am Receiver an. Ersetze bei Bedarf den Hostnamen `vuuno4k`.

   ```sh
   scp enigma2-plugin-extensions-recordingcleanup_1.0.2_all.ipk root@vuuno4k:/tmp/
   ssh root@vuuno4k
   ```

3. Installiere das Paket auf dem Receiver.

   ```sh
   opkg install /tmp/enigma2-plugin-extensions-recordingcleanup_1.0.2_all.ipk
   ```

4. Sobald keine Aufnahme läuft, starte die Enigma2-Oberfläche über das TV-Menü neu.
5. Öffne **Erweiterungen → RecordingCleanup**.

Das Paket enthält keine Installationsskripte. Die Installation löscht keine Aufnahmen und startet die Oberfläche nicht automatisch neu.

## Die fünf neuesten Folgen behalten

**Beispiel** · Im Ordner `/media/usb/movie/_Hamburg Journal` sollen die fünf neuesten Folgen bleiben.

1. **Regel anlegen.** Drücke 🟢 **Grün** und öffne das Ordnerfeld mit <kbd>OK</kbd>.
2. **Ordner auswählen.** Öffne den gewünschten Unterordner mit <kbd>OK</kbd>. Drücke erst dann 🟢 **Grün**, um den geöffneten Ordner zu übernehmen. Mit 🔵 **Blau** kannst du den Pfad auch eingeben.
3. **Grenze festlegen.** Öffne die Felder mit <kbd>OK</kbd>, wähle die Regel für die neuesten Aufnahmen und setze die Anzahl auf **5**. Speichere mit 🟢 **Grün**.
4. **Vorschau prüfen.** Drücke 🟡 **Gelb**. Kontrolliere Ordner, Anzahl und Titel. Die Vorschau verändert keine Dateien.

> [!TIP]
> Bei sieben ungeschützten Folgen sollten die beiden ältesten als Löschkandidaten erscheinen. Bei fünf oder weniger Folgen bleibt die Kandidatenliste leer.

### Fernbedienung im Hauptmenü

| Taste | Funktion |
| --- | --- |
| 🟢 **Grün** | Neue Regel hinzufügen |
| 🟡 **Gelb** | Löschvorschau für alle Regeln öffnen |
| 🔵 **Blau** | Automatik, Uhrzeit, einmalige Bereinigung und Protokoll öffnen |
| 🔴 **Rot** | Ausgewählte Regel nach Bestätigung entfernen. Die Aufnahmen bleiben erhalten. |

Nach erfolgreicher Vorschau kannst du unter 🔵 **Blau → Optionen** entweder **Einmalig bereinigen (endgültig)** oder **Automatik einschalten** wählen. Beide Aktionen erfordern eine zusätzliche Bestätigung.

## Tägliche Automatik

**Neu in 1.0.2** · Die tägliche Bereinigung ersetzt die stündliche Festplattenprüfung. Standard ist **02:00 Uhr Ortszeit**.

Unter 🔵 **Blau → Optionen → Uhrzeit der Automatik** gibst du die gewünschte Zeit als `HH:MM` ein. Die Änderung wird sofort gespeichert.

| Situation | Verhalten |
| --- | --- |
| Regel hinzugefügt, geändert oder entfernt | Automatik schaltet sich aus. Vorschau erneut prüfen und Automatik wieder einschalten. |
| Nur die Uhrzeit geändert | Automatik bleibt im bisherigen Zustand. |
| Normaler Standby | Die Bereinigung kann zur eingestellten Zeit laufen. |
| Aufnahme oder Dateiwiedergabe aktiv | Der Lauf entfällt. Es gibt keinen Nachholversuch. |
| Deep Standby, Box aus oder Uhrzeit übersprungen | Der nächste reguläre Termin gilt. |
| Neustart oder doppelte Stunde im Herbst | Höchstens ein automatischer Versuch pro lokalem Kalendertag. |

Manuelle Vorschau und Bereinigung sind vom Zeitplan unabhängig. Die letzten Meldungen findest du unter 🔵 **Blau → Optionen → Protokoll anzeigen**.

<details>
<summary>Wie vermeidet das Plugin unnötige Festplattenzugriffe?</summary>

Bei aktiver Automatik prüft ein Timer alle 30 Sekunden die lokale Uhrzeit im Arbeitsspeicher. Erst in der eingestellten Minute und bei vorhandenen Regeln greift die Automatik auf die Aufnahmeplatte zu. Bei ausgeschalteter Automatik läuft kein Timer.

Vor dem Zugriff speichert das Plugin das Datum des Laufversuchs im internen Speicher. Ein ungültiger Status oder ein Schreibfehler blockiert die automatische Bereinigung.

</details>

## Schutz vor unbeabsichtigtem Löschen

- **Ordnergrenzen.** Nur direkte `.ts`-Aufnahmen im gewählten Ordner werden berücksichtigt. Unterordner bleiben unberührt.
- **Schutzfrist.** Dateien, deren Inhalt oder Metadaten sich in der letzten Stunde geändert haben, bleiben geschützt.
- **Laufende Nutzung.** Meldet Enigma2 eine Aufnahme oder dateibasierte Wiedergabe einschließlich Streams, findet keine Bereinigung statt.
- **Datenträger.** Das Plugin prüft Mount-Ziel und Dateisystem-UUID. Eine fehlende oder abweichende UUID, ein geändertes Mount-Ziel oder eine ungültige Regel blockiert die Bereinigung.

<details>
<summary>Unterstützte Dateisysteme, Begleitdateien und technische Grenzen</summary>

**Speicherort.** Unterstützt werden Unterordner lokal eingehängter ext2-, ext3-, ext4-, XFS- und Btrfs-Dateisysteme unter `/media`. Mount-Stammverzeichnisse und Netzwerkfreigaben sind ausgeschlossen. Der vorgeschlagene Startpfad `/media/usb/movie/` muss auf dem Receiver geprüft werden. Beim Anlegen einer Regel werden symbolische Links im Ordnerpfad aufgelöst.

**Aufnahmezeit.** Das Plugin verwendet den plausiblen Aufnahmestart aus Zeile 4 der `.ts.meta`-Datei. Andernfalls gilt die Änderungszeit der `.ts`-Datei.

**Zusammengehörige Dateien.** Zur Aufnahme `Folge.ts` gehören beispielsweise `Folge.ts.001`, `Folge.ts.meta`, `Folge.ts.ap`, `Folge.ts.sc`, `Folge.ts.cuts`, `Folge.eit` und `Folge.txt`. Nur exakt zugeordnete Dateien werden mitgelöscht. Sie zählen nicht als eigene Folgen. Fremddateien, Symlinks, Hardlinks und ungewöhnliche Dateisätze bleiben geschützt.

**Grenzen.** Das Plugin prüft Dateifingerabdrücke und offene Dateideskriptoren über `/proc`. Externe Zugriffe lassen sich damit nicht vollständig ausschließen. Bei einem Fehler kann ein Dateisatz teilweise gelöscht sein. Da die Prüfung in der Enigma2-Hauptschleife läuft, kann die Oberfläche bei großen Ordnern kurzzeitig stocken.

</details>

## Wartung

<details>
<summary>Dateien und Protokolle auf dem Receiver</summary>

| Inhalt | Pfad |
| --- | --- |
| Plugin | `/usr/lib/enigma2/python/Plugins/Extensions/RecordingCleanup/` |
| Regeln und Einstellungen | `/etc/enigma2/recordingcleanup.json` |
| Letzter automatischer Laufversuch | `/etc/enigma2/recordingcleanup-last-run.json` |
| Protokoll (Rotation bei 256 KiB) | `/etc/enigma2/recordingcleanup.log` |
| Vorheriges Protokoll | `/etc/enigma2/recordingcleanup.log.old` |

</details>

<details>
<summary>Deinstallation</summary>

Schalte die Automatik aus. Warte, bis keine Aufnahme mehr läuft, und führe auf dem Receiver folgenden Befehl aus.

```sh
opkg remove enigma2-plugin-extensions-recordingcleanup
```

Starte anschließend die Enigma2-Oberfläche neu. Regeln und Protokolle bleiben erhalten. Prüfe vor einer erneuten Installation, ob die gespeicherte Automatik ausgeschaltet ist.

</details>

## Entwicklung und Teststand

Für **1.0.2** wurden 23 lokale Tests mit temporären Dateien und simulierten Enigma2-Komponenten erfolgreich ausgeführt. Der Praxistest dieser Version auf der Vu+ Uno 4K mit OpenATV 8.0.1 und dem verwendeten Skin steht noch aus.

[Dateisystem und Regeln](src/RecordingCleanup/engine.py) · [Oberfläche und Zeitsteuerung](src/RecordingCleanup/plugin.py) · [Tests](tests/)

Tests unter Linux im Projektverzeichnis ausführen.

```sh
python3 -m unittest discover -s tests -v
```

OpenATV-Referenzen · [StartEnigma.py](https://github.com/openatv/enigma2/blob/master/lib/python/StartEnigma.py) · [ConfigList.py](https://github.com/openatv/enigma2/blob/master/lib/python/Components/ConfigList.py) · [servicedvb.cpp](https://github.com/openatv/enigma2/blob/master/lib/service/servicedvb.cpp)
