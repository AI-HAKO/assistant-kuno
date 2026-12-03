---
name: kuno-stimmen
version: 0.1.3
description: >
  Schreibt aus eingescannten Chornoten (PDF/Foto in @Noten/) die Stimmen Sopran, Alt, Tenor
  und Bass heraus (Audiveris, Prüfung Takt für Takt gegen den Scan, Kuno-Notation
  @Noten/<Stück>.md) und erzeugt je Register MP3s zum Üben in @Audio/<Stück>/: allein und
  hervorgehoben, standardmäßig auf dem eigenen Klavier des Users (Yamaha CP300)
  aufgenommen, sonst mit SoundFont-Klavier oder Chor-Klang. Verwenden bei "Mach Übe-MP3s aus …",
  "Stimmen herausschreiben", "Chornoten zu MP3", "Sopran/Alt/Tenor/Bass zum Üben".
---

# Chorstimmen zu Übe-MP3s

Alle Befehle laufen über die Arbeitspferde, jeder als **einzelner** Bash-Aufruf ohne `cd`, `;`, `&&`, `|`. Pfade aus Ausgaben übernimmst du wörtlich. `<skill>` ist der Ordner dieser Datei, `<scratch>` dein Scratchpad.

| Programm | Aufruf |
|---|---|
| Notenerkennung | `~/.aibos/bin/audiveris -batch -export -output <scratch>/omr -- <bild.png> …` |
| Kunos Werkzeug | `~/.aibos/bin/kuno-python <skill>/kuno.py <befehl> …` (Befehle im Kopf von `kuno.py`) |

Fehlt ein Programm (Exit 127), meldest du: „Das Paket worker-audiveris bzw. worker-kuno ist nicht vollständig geladen; `aibos --fetch`.“ Mehr nicht.

## Ablauf

1. **Scan finden:** in `@Noten/`; fehlt er, bittest du den User, ihn dort abzulegen. Bild ansehen (Read). Ist er schief, unscharf oder unter etwa 300 dpi, bitte um einen neuen Scan.
2. **Seiten als Bild:** `kuno.py seite <scan.pdf> <scratch>/img/<kurz>.png`; bei einer Doppelseite (zwei Notenseiten nebeneinander) mit `--teilen` → `<kurz>-L.png`, `<kurz>-R.png`. Audiveris je Seite einzeln, sonst geraten die Systeme durcheinander.
3. **Erkennen:** Audiveris auf alle Seitenbilder, dann `kuno.py entwurf <scratch>/omr/<kurz>-L.mxl <scratch>/omr/<kurz>-R.mxl`. Der Entwurf ordnet nach Hals (oben: hoch Sopran, runter Alt; unten: hoch Tenor, runter Bass) und markiert unsichere Takte (`% prüfen:`).
4. **Takt für Takt prüfen** (das Herzstück): Je System `kuno.py raster <seite.png> x0 y0 x1 y1 <scratch>/img/<name>.png` (Anteile 0..1, halbe Systembreite) und mit Read ansehen; die Beschriftung zeigt Linien und Zwischenräume. Für Feinheiten `kuno.py zoom …` mit einem Takt. Erfahrung:
   - Tonhöhen von Audiveris stimmen meist; die Fehler liegen in **Rhythmus, Stimmzuordnung und Unisono** (eine Note mit Hals nach oben und unten gehört beiden Stimmen; zwei Köpfe an einem Hals sind zwei Stimmen).
   - Vorzeichen gelten bis zum Taktende; Haltebögen über den Taktstrich beachten.
   - Abschnitte einstimmig oder zweistimmig (Frauen/Männer)? Dann beide Stimmen gleich schreiben.
   - Prüfe Akkordsymbole gegen den Zusammenklang; ein Widerspruch zeigt meist einen Lesefehler.
5. **Kuno-Notation schreiben:** `@Noten/<Stück>.md` mit Frontmatter (`titel`, `quelle`, `takt`, `tempo` in Vierteln je Minute, `einzaehlen`, `ablauf`) und Abschnitten `## <Name>` mit Zeilen `S:`, `A:`, `T:`, `B:`; Format im Kopf von `kuno.py`. Den **Ablauf** (Strophen, Refrain, D.C. al Fine, Klammern) und das **Tempo** legst du vorher mit dem User fest; Vorschlag für den Ablauf: so oft wie Strophen, mit Refrain dazwischen wie notiert. Beim Tempo nennst du das notierte und fragst, ob es so bleiben soll (beim ersten Stück wollte der User 140 statt 150). `anschlag:` musst du nicht setzen, Standard ist 70 (vom User gewählt). Setze immer `zaehlen: "@Audio/Zählstimme"` (siehe *Zählstimme*).
6. **Prüfen:** `kuno.py pruefen @Noten/<Stück>.md` muss `OK` melden (Taktlängen, Stimmenzahl). Hinweise zum Umfang ansehen.
7. **Erst SoundFont-Probe hören:** Erzeuge zuerst die SoundFont-MP3s (unten) und spiele dem User jede Stimme „allein“ mit `/usr/bin/afplay` vor (die ersten 1–2 Minuten reichen). Korrigiere, was er hört, und nimm erst danach auf dem Klavier auf.
8. **MP3s — Standard ist das eigene Klavier (CP300):** Frag den User, ob CP300 und UMC202HD angeschlossen und eingeschaltet sind, prüfe mit `kuno.py geraete` (muss `CP300 Port2` zeigen) und nimm dann auf wie unter *Mit dem eigenen Klavier aufnehmen*. Den SoundFont-Klang findet der User zu synthetisch; nur wenn das Klavier nicht verfügbar ist oder der User es wünscht, erzeugst du SoundFont-MP3s: `kuno.py mp3 @Noten/<Stück>.md --ziel "@Audio/<Stück>"`; Ohne `--fertig` landen sie in `@Audio/<Stück>/Probe/` (Proben zum Vorhören), mit `--fertig` direkt in `@Audio/<Stück>/`; Optionen `--klang chor`, `--tempo N`, `--einzaehlen N`, `--nur S,A`, `--fassung allein|betont|beide`, `--hintergrund N` (Lautstärke der mitklingenden Stimmen 0..127, Standard 64; der User fand 38 zu leise), `--anschlag N` (Anschlagstärke 1..127, weicher = kleiner; auch als `anschlag:` im Frontmatter; Standard 70, der User mag 70 lieber als 100). Der Klavierklang ist gebunden (jeder Ton klingt 0,06 s in den nächsten hinein) und warm (sanfter Tiefpass bei 4 kHz, gegen das Blecherne), ohne Hall; so hat ihn der User nach Hörproben gewählt. Den Chorklang mag der User nicht, auch nicht mit Legato, Vibrato oder Hall; Klavier ist der Standard. Ergebnis: `Sopran allein_<Stück>.mp3`, `Sopran zus._<Stück>.mp3` (hervorgehoben) usw., mit Chor-Klang mit ` (Chor)` am Ende (siehe *Dateinamen*). Beim ersten Lauf lädt das Werkzeug den SoundFont (32 MB) nach `~/.aibos/models/worker-kuno/`.
9. **Abschluss:** Dateien mit Dauer nennen; unsichere Stellen (Takt, Stimme) offen sagen; anbieten, Stellen nach Gehör des Users zu korrigieren (dann Schritt 5–8 erneut). Nichts committen ohne Rückfrage.

## Zählstimme

In Pausen ab einem halben Takt zählt eine leise Stimme die Schläge mit, und zwar mit ihrer Zahl im Takt: Endet eine Phrase auf Schlag 3 im 6/4-Takt, zählt sie „vier, fünf, sechs“, ganze Pausentakte zählt sie „eins … sechs“. Pausen nach dem letzten Ton werden nicht gezählt. Die Zählstimme ist **die eigene Stimme des Users** in `@Audio/Zählstimme/<tempo>/` (Bausteine `1.wav`–`8.wav` und `zaehlstimme.json` mit dem Ankerpunkt je Wort). Kuno nimmt den Ordner mit dem nächstgelegenen Tempo und setzt jeden Anker genau auf den Schlag. macOS-Stimmen (`--zaehlen Anna`) findet der User unnatürlich.

- Frontmatter `zaehlen: "@Audio/Zählstimme"`, alternativ `--zaehlen <ordner>|aus` bei `mp3`, `klavier` und `aufnahme`; Lautstärke `--zaehlen-laut 0..1` (Standard 0.3, vom User bestätigt).
- Bei `klavier` hört man beim Aufnehmen nur das Klavier: Holzblock-Vorzähler und Zählstimme mischt Kuno erst danach in die MP3. Das sagst du dem User vorher.
- **Neue Zählroutine aufnehmen:** `kuno.py eingaenge` listet die Audio-Eingänge; `kuno.py stimme "@Audio/Zählstimme" --eingang Mikrofon --tempo 150` spielt einen Holzblock-Takt, danach zählt der User dreimal ruhig im Fluss „eins … acht“. Kuno findet sein Tempo, schneidet die mittlere Runde in Bausteine und behält `aufnahme-roh.wav`. Klingt ein Wort abgeschnitten (meist Zischlaute: f, s, chs), mit `--roh <ordner>/<tempo>/aufnahme-roh.wav` neu schneiden statt neu aufnehmen.

## Dateinamen und Ablage

Damit jede Sängerin und jeder Sänger am Handy die eigene Stimme sofort findet, beginnt jeder Name mit dem **Register**, dann `allein` oder `zus.`, dann `_` und der Titel (vom User so festgelegt, 2026-12-03):

| Datei | Inhalt |
|---|---|
| `@Audio/<Stück>/Sopran allein_<Stück>.mp3` | nur die eigene Stimme |
| `@Audio/<Stück>/Sopran zus._<Stück>.mp3` | eigene Stimme voll, die übrigen leise dazu („betont“) |
| `@Audio/<Stück>/Probe/…` | SoundFont-Proben zum Vorhören, gleiche Namen; nicht für den Chor |

Im Liedordner liegen also genau die 8 Dateien für den Chor. Kein „(CP300)“ mehr im Namen: Das eigene Klavier ist der Standard. Den Namen bildet `datei_name()` in `kuno.py`; gib keine eigenen Namen vor.

## Mit dem eigenen Klavier aufnehmen (Standard)

Der bevorzugte Weg: Statt des SoundFonts spielt Kuno das Digitalpiano des Users: Yamaha CP300 per USB (MIDI), Line-Out → Behringer UMC202HD (USB-Audio). Kuno spielt das Klavier über MIDI und nimmt zugleich selbst vom UMC auf, ohne GarageBand.

- **Normalfall:** `kuno.py klavier @Noten/<Stück>.md --serie "S:betont,S:allein,A:betont,A:allein,T:betont,T:allein,B:betont,B:allein" --ziel "@Audio/<Stück>"` (gut 3 min je Fassung, also im Hintergrund starten). Je Fassung ein Takt Vorzähler mit hohen Klaviertönen, der beim Schneiden durch den gewohnten Holzblock ersetzt wird; betonte Stimme mit dem Anschlag, die übrigen mit `--hintergrund`/127 davon (Standard 64 = halb). Ergebnis `@Audio/<Stück>/Sopran zus._<Stück>.mp3`, `Sopran allein_<Stück>.mp3` usw. (siehe *Dateinamen*); die SoundFont-Proben bleiben in `Probe/`. Meldet das Werkzeug „fast übersteuert“, soll der User die Gain-Knöpfe am UMC zurückdrehen.
- **CP300-Eigenheiten:** MIDI nur über **CP300 Port2, Kanal 1** (beim CP300 USB-Kanal 17 = „Keyboard“, spielt den am Bedienfeld gewählten Klang); Port1 = Kanal 1–16 geht an die Song-Spuren. Der **Yamaha USB-MIDI Driver** (V1.5, macOS 11–26) ist nötig und greift erst **nach einem Neustart des Macs**; vorher erscheint das CP300 in `kuno.py geraete`, überträgt aber nichts.
- **LocalControl muss On sein** ([MIDI SETTING] am CP300). Bei Off schweigt der Klang auch für Kunos MIDI über Port2, weil Kanal 17 wie die eigene Tastatur wirkt.
- **Fehlersuche bei „Aufnahme ist stumm“:** Erst ohne MIDI prüfen: Der User spielt ein paar Tasten. Leuchten die Signal-LEDs am UMC und kommt Ton an, aber Kunos MIDI-Akkord bleibt stumm, ist die USB-MIDI-Strecke hängen geblieben, etwa nach einem Wackelkontakt am USB-Adapter. Neu einstecken hilft nicht, nur ein **Neustart des Macs** (2026-12-02).
- Das aufrufende Programm braucht die Mikrofon-Erlaubnis von macOS; ohne sie ist die Aufnahme stumm (Fehlermeldung).
- **Mit GarageBand** (falls gewünscht): `kuno.py spielen … --stimme S --fassung betont` spielt nur; der User nimmt in GarageBand auf (Eingang Stereo „1+2 (UMC202HD)“, Kompressor/Hall aus, GarageBand braucht die Mikrofon-Erlaubnis), exportiert WAV; `kuno.py aufnahme @Noten/<Stück>.md <export.wav> --stimme S --fassung betont --ziel "@Audio/<Stück>"` macht daraus die MP3.
