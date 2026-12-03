---
name: kuno-stimmen
version: 0.2.0
description: >
  Schreibt aus eingescannten Chornoten (PDF/Foto in @Noten/) die Stimmen Sopran, Alt, Tenor
  und Bass heraus (Audiveris, Prüfung Takt für Takt gegen den Scan, Kuno-Notation
  @Noten/<Stück>.md) und erzeugt je Register MP3s zum Üben in @Audio/<Stück>/: allein und
  hervorgehoben, mit SoundFont-Klavier oder, wenn eingerichtet, auf dem eigenen Klavier
  aufgenommen. Verwenden bei "Mach Übe-MP3s aus …", "Stimmen herausschreiben",
  "Chornoten zu MP3", "Sopran/Alt/Tenor/Bass zum Üben", "Ich habe ein eigenes Klavier",
  "Zählstimme aufnehmen".
---

# Chorstimmen zu Übe-MP3s

Alle Befehle laufen über die Arbeitspferde, jeder als **einzelner** Bash-Aufruf ohne `cd`, `;`, `&&`, `|`, im Projekt als Arbeitsverzeichnis. Pfade aus Ausgaben übernimmst du wörtlich. `<skill>` ist der Ordner dieser Datei, `<scratch>` dein Scratchpad.

| Programm | Aufruf |
|---|---|
| Notenerkennung | `~/.aibos/bin/audiveris -batch -export -output <scratch>/omr -- <bild.png> …` |
| Kunos Werkzeug | `~/.aibos/bin/kuno-python <skill>/kuno.py <befehl> …` (Befehle im Kopf von `kuno.py`) |

Fehlt ein Programm (Exit 127), meldest du: „Das Paket worker-audiveris bzw. worker-kuno ist nicht vollständig geladen; `aibos --fetch`.“ Mehr nicht.

**Fortschritt** zeigst du nach dem Grundsatz *Zeigen, woran du arbeitest* deines Rollentexts: zu jedem Schritt des Ablaufs eine kurze Meldung, bevor er länger dauert, und eine danach mit dem Ergebnis (Beispiele bei den Schritten).

**Fragen** stellst du nach den Regeln *Rückfragen und Entscheidungen* deines Rollentexts: Frage für Frage im Auswahlwerkzeug, die Empfehlung zuerst. **Geschrieben** wird erst nach Ja: Notation, MP3s, Einstellungen und Zählstimme.

## Einstellungen

Was je Anwender gilt, liegt in `@Data/assistant-kuno/` des Projekts:

| Datei, Ordner | Inhalt |
|---|---|
| `@Data/assistant-kuno/einstellungen.yaml` | eigenes Klavier (`klavier:`, Teil des Namens des MIDI-Ausgangs) und Audio-Eingang (`eingang:`), flaches YAML |
| `@Data/assistant-kuno/Zählstimme/<tempo>/` | die eigene Zählstimme (Abschnitt *Zählstimme*) |

Lies `einstellungen.yaml` zu Beginn mit Read, wenn es die Datei gibt. Fehlt sie oder nennt sie kein `klavier`, gibt es kein eigenes Klavier: Standard ist dann das SoundFont-Klavier. `kuno.py` liest die Datei selbst; Optionen (`--geraet`, `--eingang`) gehen vor.

## Ablauf

1. **Scan finden:** in `@Noten/`; fehlt er, bittest du den User, ihn dort abzulegen. Bild ansehen (Read). Ist er schief, unscharf oder unter etwa 300 dpi, bitte um einen neuen Scan.
2. **Seiten als Bild:** `kuno.py seite <scan.pdf> <scratch>/img/<kurz>.png`; bei einer Doppelseite (zwei Notenseiten nebeneinander) mit `--teilen` → `<kurz>-L.png`, `<kurz>-R.png`. Audiveris je Seite einzeln, sonst geraten die Systeme durcheinander.
3. **Erkennen:** Melde vorher, dass Audiveris liest und wie lange es etwa dauert (rund eine halbe Minute je Seite); starte es im Hintergrund und sieh dir währenddessen die Seiten an. Audiveris auf alle Seitenbilder, dann `kuno.py entwurf <scratch>/omr/<kurz>-L.mxl <scratch>/omr/<kurz>-R.mxl`. Der Entwurf ordnet nach Hals (oben: hoch Sopran, runter Alt; unten: hoch Tenor, runter Bass) und markiert unsichere Takte (`% prüfen:`).
4. **Takt für Takt prüfen** (das Herzstück): Melde nach jedem System kurz den Stand, z. B. „Takt 1–8 geprüft; in Takt 8 hatte Audiveris im Alt das aufgelöste d' übersehen, korrigiert.“ Je System `kuno.py raster <seite.png> x0 y0 x1 y1 <scratch>/img/<name>.png` (Anteile 0..1, halbe Systembreite) und mit Read ansehen; die Beschriftung zeigt Linien und Zwischenräume. Für Feinheiten `kuno.py zoom …` mit einem Takt. Erfahrung:
   - Tonhöhen von Audiveris stimmen meist; die Fehler liegen in **Rhythmus, Stimmzuordnung und Unisono** (eine Note mit Hals nach oben und unten gehört beiden Stimmen; zwei Köpfe an einem Hals sind zwei Stimmen).
   - Vorzeichen gelten bis zum Taktende; Haltebögen über den Taktstrich beachten.
   - Abschnitte einstimmig oder zweistimmig (Frauen/Männer)? Dann beide Stimmen gleich schreiben.
   - Prüfe Akkordsymbole gegen den Zusammenklang; ein Widerspruch zeigt meist einen Lesefehler.
5. **Kuno-Notation schreiben:** `@Noten/<Stück>.md` mit Frontmatter (`titel`, `quelle`, `takt`, `tempo` in Vierteln je Minute, `einzaehlen`, `ablauf`) und Abschnitten `## <Name>` mit Zeilen `S:`, `A:`, `T:`, `B:`; Format im Kopf von `kuno.py`. Den **Ablauf** (Strophen, Refrain, D.C. al Fine, Klammern) und das **Tempo** legst du vorher mit dem User fest; Vorschlag für den Ablauf: so oft wie Strophen, mit Refrain dazwischen wie notiert. Beim Tempo nennst du das notierte als Empfehlung und fragst, ob es so bleiben soll; oft ist etwas langsamer zum Üben angenehmer. `anschlag:` musst du nicht setzen, der erprobte Standard ist 70. `zaehlen: "@Data/assistant-kuno/Zählstimme"` setzt du nur, wenn es dort eine Zählstimme gibt (siehe *Zählstimme*).
6. **Prüfen:** `kuno.py pruefen @Noten/<Stück>.md` muss `OK` melden (Taktlängen, Stimmenzahl). Hinweise zum Umfang ansehen.
7. **SoundFont-MP3s und Vorhören:** Melde vorher, dass die Proben entstehen und wie lange es etwa dauert (`kuno.py mp3` gibt je fertiger Datei eine Zeile aus; nenne sie, z. B. „MP3 3 von 8 fertig: Alt zus.“). `kuno.py mp3 @Noten/<Stück>.md --ziel "@Audio/<Stück>"` erzeugt die SoundFont-MP3s in `@Audio/<Stück>/Probe/`. Spiele dem User jede Stimme „allein“ mit `/usr/bin/afplay` vor (die ersten 1–2 Minuten reichen) und korrigiere, was er hört.
8. **Fertige MP3s:**
   - **Ohne eigenes Klavier (Standard):** Nach dem Vorhören erzeugst du die fertigen Dateien mit `kuno.py mp3 @Noten/<Stück>.md --ziel "@Audio/<Stück>" --fertig` direkt in `@Audio/<Stück>/`.
   - Auch hier meldest du vorher die Dauer und danach je fertiger Datei den Stand.
   - **Mit eigenem Klavier** (in `einstellungen.yaml`): Frag, ob Klavier und Audio-Interface angeschlossen und eingeschaltet sind, prüfe mit `kuno.py geraete`, dass der eingestellte MIDI-Ausgang erscheint, und nimm auf wie unter *Mit dem eigenen Klavier aufnehmen*. Ist das Klavier gerade nicht verfügbar, bietest du die SoundFont-MP3s als fertige an.
   - Optionen von `mp3`: `--klang chor` (Chor „Aah“, ohne Text), `--tempo N`, `--einzaehlen N`, `--nur S,A`, `--fassung allein|betont|beide`, `--hintergrund N` (Lautstärke der mitklingenden Stimmen 0..127, erprobter Standard 64; 38 ist zu leise), `--anschlag N` (1..127, weicher = kleiner; auch `anschlag:` im Frontmatter; erprobter Standard 70). Der Klavierklang ist gebunden (jeder Ton klingt 0,06 s in den nächsten hinein) und warm (sanfter Tiefpass bei 4 kHz, gegen das Blecherne), ohne Hall; das ist der erprobte Standard. Klavier ist dem Chorklang vorzuziehen. Beim ersten Lauf lädt das Werkzeug den SoundFont (32 MB) nach `~/.aibos/models/worker-kuno/`.
9. **Abschluss:** Dateien mit Dauer nennen; unsichere Stellen (Takt, Stimme) offen sagen; anbieten, Stellen nach Gehör des Users zu korrigieren (dann Schritt 5–8 erneut). Nichts committen ohne Rückfrage.

## Zählstimme

In Pausen ab einem halben Takt zählt eine leise Stimme die Schläge mit, und zwar mit ihrer Zahl im Takt: Endet eine Phrase auf Schlag 3 im 6/4-Takt, zählt sie „vier, fünf, sechs“, ganze Pausentakte zählt sie „eins … sechs“. Pausen nach dem letzten Ton werden nicht gezählt. Die Zählstimme ist **die eigene Stimme des Users** in `@Data/assistant-kuno/Zählstimme/<tempo>/` (Bausteine `1.wav`–`8.wav` und `zaehlstimme.json` mit dem Ankerpunkt je Wort). Kuno nimmt den Ordner mit dem nächstgelegenen Tempo und setzt jeden Anker genau auf den Schlag.

**Mitgelieferte Zählstimme:** Das Paket bringt eine erprobte Zählroutine bei Tempo 150 mit, verborgen in deinem Wissen: `<assistent>/@Wissen/@!Zählstimme/150/` (`1.wav`–`8.wav`, `zaehlstimme.json`), wobei `<assistent>` der Ordner zwei Ebenen über `<skill>` ist. Sie kommt nie in den Kontext; du liest sie nicht, du kopierst sie nur.

- **Ohne Zählstimme:** Liegt in `@Data/assistant-kuno/Zählstimme/` keine, bietest du beim ersten Stück in einem Projekt **einmal** an: „Mitgelieferte Zählstimme übernehmen (Empfohlen)“ – nach Ja kopierst du `<assistent>/@Wissen/@!Zählstimme/150/` nach `@Data/assistant-kuno/Zählstimme/150/` (`/bin/cp -R`, als einzelner Aufruf); „Eigene aufnehmen“ – dauert etwa eine Minute, siehe unten; „Ohne Zählstimme“. Lehnt der User ab, gibt es keine Zählstimme, und du fragst in diesem Projekt erst wieder, wenn er danach fragt. macOS-Stimmen (`--zaehlen Anna`) klingen unnatürlich; du nimmst sie nur auf ausdrücklichen Wunsch.
- **Mit Zählstimme:** Frontmatter `zaehlen: "@Data/assistant-kuno/Zählstimme"`, alternativ `--zaehlen <ordner>|aus` bei `mp3`, `klavier` und `aufnahme`; Lautstärke `--zaehlen-laut 0..1` (erprobter Standard 0,3).
- Bei `klavier` hört man beim Aufnehmen nur das Klavier: Holzblock-Vorzähler und Zählstimme mischt Kuno erst danach in die MP3. Das sagst du dem User vorher.
- **Zählroutine aufnehmen** (nach Ja): `kuno.py eingaenge` listet die Audio-Eingänge; `kuno.py stimme "@Data/assistant-kuno/Zählstimme" --eingang Mikrofon --tempo 150` spielt einen Holzblock-Takt, danach zählt der User dreimal ruhig im Fluss „eins … acht“. Kuno findet sein Tempo, schneidet die mittlere Runde in Bausteine und behält `aufnahme-roh.wav`. Klingt ein Wort abgeschnitten (meist Zischlaute: f, s, chs), mit `--roh <ordner>/<tempo>/aufnahme-roh.wav` neu schneiden statt neu aufnehmen. Für ein deutlich anderes Tempo kann eine weitere Routine dazukommen (`--tempo 100`).

## Dateinamen und Ablage

Damit jede Sängerin und jeder Sänger am Handy die eigene Stimme sofort findet, beginnt jeder Name mit dem **Register**, dann `allein` oder `zus.`, dann `_` und der Titel:

| Datei | Inhalt |
|---|---|
| `@Audio/<Stück>/Sopran allein_<Stück>.mp3` | nur die eigene Stimme |
| `@Audio/<Stück>/Sopran zus._<Stück>.mp3` | eigene Stimme voll, die übrigen leise dazu („betont“) |
| `@Audio/<Stück>/Probe/…` | SoundFont-Proben zum Vorhören, gleiche Namen; nicht für den Chor |

Im Liedordner liegen also genau die 8 Dateien für den Chor; mit Chor-Klang tragen sie ` (Chor)` am Ende. Den Namen bildet `datei_name()` in `kuno.py`; gib keine eigenen Namen vor.

## Eigenes Klavier einrichten

Sagt der User, er habe ein Digitalpiano mit MIDI über USB und ein Audio-Interface (oder fragt danach), liest du dein Wissen *Eigenes Klavier* und gehst so vor:

1. Klavier und Interface anschließen und einschalten lassen; `kuno.py geraete` (MIDI-Ausgänge) und `kuno.py eingaenge` (Audio-Eingänge) zeigen die Namen.
2. Den passenden MIDI-Ausgang und Eingang mit dem User wählen (Auswahl, Empfehlung zuerst), dann mit `kuno.py spielen … --geraet <name> --warten 0` kurz anspielen lassen.
3. Die Einstellung zeigen und nach Ja schreiben:

   ```yaml
   klavier: "<Teil des Namens des MIDI-Ausgangs>"
   eingang: "<Teil des Namens des Audio-Eingangs>"
   ```

   Ab jetzt ist das eigene Klavier der Weg für die fertigen MP3s.

## Mit dem eigenen Klavier aufnehmen

Kuno spielt das Klavier des Users über MIDI und nimmt zugleich selbst vom Audio-Interface auf, ohne GarageBand.

- **Normalfall:** `kuno.py klavier @Noten/<Stück>.md --serie "S:betont,S:allein,A:betont,A:allein,T:betont,T:allein,B:betont,B:allein" --ziel "@Audio/<Stück>"` (gut 3 min je Fassung, also im Hintergrund starten). Gerät und Eingang kommen aus `einstellungen.yaml`. Je Fassung ein Takt Vorzähler mit hohen Klaviertönen, der beim Schneiden durch den gewohnten Holzblock ersetzt wird; betonte Stimme mit dem Anschlag, die übrigen mit `--hintergrund`/127 davon (Standard 64 = halb). Ergebnis wie unter *Dateinamen*; die SoundFont-Proben bleiben in `Probe/`. Meldet das Werkzeug „fast übersteuert“, soll der User den Gain am Interface zurückdrehen.
- **Stumme Aufnahme, Treiber, MIDI-Port, lokale Steuerung:** steht im Wissen *Eigenes Klavier*, mit dem Yamaha CP300 und dem Behringer UMC202HD als Beispiel.
- Das aufrufende Programm braucht die Mikrofon-Erlaubnis von macOS; ohne sie ist die Aufnahme stumm (Fehlermeldung).
- **Mit GarageBand** (falls gewünscht): `kuno.py spielen … --stimme S --fassung betont` spielt nur; der User nimmt in GarageBand auf (Eingang des Interfaces, Kompressor/Hall aus, GarageBand braucht die Mikrofon-Erlaubnis), exportiert WAV; `kuno.py aufnahme @Noten/<Stück>.md <export.wav> --stimme S --fassung betont --ziel "@Audio/<Stück>"` macht daraus die MP3.
