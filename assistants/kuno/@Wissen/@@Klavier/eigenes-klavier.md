# Eigenes Klavier

Wie Kuno ein eigenes Digitalpiano spielt und aufnimmt: Der Mac schickt die Noten per MIDI über USB ans Klavier, der Klang kommt über die Line-Ausgänge des Klaviers in ein Audio-Interface und von dort per USB zurück in den Mac. GarageBand braucht es dafür nicht. Ausgearbeitetes Beispiel ist ein **Yamaha CP300** mit einem **Behringer U-Phoria UMC202HD**; Angaben, die nur für diese Geräte gelten, sind mit *CP300* bzw. *UMC202HD* gekennzeichnet.

## Was man braucht

| Teil | Anforderung |
|---|---|
| Digitalpiano | MIDI über USB (oder MIDI-Buchsen mit USB-MIDI-Adapter), Line- oder Kopfhörer-Ausgang |
| Audio-Interface | zwei Line-Eingänge (Stereo), USB zum Mac |
| Mac | macOS; das Programm, aus dem Kuno läuft (z. B. die Claude-App), mit **Mikrofon-Erlaubnis** |

## Verkabelung

| Von | Nach | Zweck |
|---|---|---|
| Klavier, USB | Mac | MIDI: Mac spielt das Klavier |
| Klavier, Line-Ausgang L | Interface, Eingang 1 | Klang links |
| Klavier, Line-Ausgang R | Interface, Eingang 2 | Klang rechts |
| Interface, USB | Mac | Klang in den Mac, oft auch Strom für das Interface |
| Kopfhörer | Interface, Kopfhörer-Ausgang | Mithören |

*UMC202HD:* Ohne sein USB-Kabel bleibt es dunkel und stumm, der Mac sieht es nicht. *CP300:* Line-Ausgänge sind OUTPUT L/MONO und R (6,3-mm-Klinke); XLR-Ausgänge, MIDI-Buchsen und AUX IN werden nicht gebraucht.

## Einmalige Einrichtung am Mac

1. **Treiber**, falls das Klavier einen braucht. *CP300:* Yamaha USB-MIDI Driver 1.5.x (macOS 11–26); fragt macOS danach, unter *Systemeinstellungen → Datenschutz & Sicherheit* erlauben. **Danach den Mac neu starten:** Ohne Neustart erscheint das CP300 als MIDI-Gerät, überträgt aber nichts.
2. **Mikrofon-Erlaubnis** für das Programm, aus dem Kuno läuft (*Systemeinstellungen → Datenschutz & Sicherheit → Mikrofon*). Ohne sie ist jede Aufnahme stumm.
3. **Geräte prüfen:** `kuno.py geraete` listet die MIDI-Ausgänge, `kuno.py eingaenge` die Audio-Eingänge. Beide Geräte müssen erscheinen.

## Einstellungen am Klavier

Kuno sendet keinen Klangwechsel; er spielt mit dem Klang, der am Bedienfeld gewählt ist (z. B. Grand Piano). Wichtig ist, dass die MIDI-Noten am **Klang der Tastatur** ankommen, nicht an einer Song- oder Begleitspur, und dass die **lokale Steuerung** (Local Control) eingeschaltet ist.

*CP300* (Taste **[MIDI SETTING]**, Bedienungsanleitung S. 64–66):

| Eintrag | Soll | Warum |
|---|---|---|
| LocalControl | **On** | Bei Off schweigt der Klang, auch für Kunos MIDI, weil Kanal 17 wie die eigene Tastatur wirkt |
| MidiInChannel, Ch17 | Keyboard (Werkseinstellung) | Kanal 17 spielt den am Bedienfeld gewählten Klang |
| MidiInChannel, Ch1–Ch16 | Song (Werkseinstellung) | gehen an die Song-Spuren |

Am Mac entspricht **„CP300 Port2“, Kanal 1** dem USB-Kanal 17, also „Keyboard“. Kuno spielt deshalb über Port2; über Port1 landen die Noten bei den Song-Spuren. In `@Data/assistant-kuno/einstellungen.yaml` steht dann `klavier: "CP300 Port2"`.

## Einstellungen am Interface

- Eingänge auf **Line** (beim *UMC202HD* der INST-Schalter nicht gedrückt).
- **Gain** an beiden Eingängen gleich, etwa 12 Uhr. Die Pegel-LEDs dürfen beim kräftigen Spielen grün flackern, nie rot werden. Kuno meldet „fast übersteuert“, wenn die Spitze über 0,97 liegt; dann den Gain etwas zurückdrehen. Gute Aufnahmen haben Spitzen um 0,5.
- Zum Mithören Direct Monitor und Kopfhörer-Lautstärke aufdrehen.

In `einstellungen.yaml` genügt ein Teil des Namens, beim *UMC202HD* etwa `eingang: "UMC"`.

## Während der Aufnahme

- Nicht auf dem Klavier spielen und an Klavier und Interface nichts verstellen.
- Den Mac nicht zuklappen und nicht schlafen lassen.
- Nicht über den Mac telefonieren: macOS schaltet dabei die Tonwege um und unterbricht die Aufnahme kurz (eine Lücke digitaler Stille); die Fassung muss dann neu aufgenommen werden.

Jede Fassung dauert so lang wie das Stück plus etwa 7 s; acht Fassungen eines dreiminütigen Stücks also knapp eine halbe Stunde.

## Fehlersuche

| Fehlerbild | Ursache | Lösung |
|---|---|---|
| `geraete` zeigt das Klavier nicht | Treiber fehlt, Kabel | Treiber installieren, Mac neu starten; Kabel prüfen |
| Klavier wird angezeigt, spielt aber nichts | Treiber nach der Installation noch nicht aktiv | Mac neu starten |
| Kuno spielt mit falschem Klang oder gar nicht | falscher MIDI-Port oder Kanal (*CP300:* Port1 statt Port2, Ch17 ≠ Keyboard) | Port und Kanal nach *Einstellungen am Klavier*, `einstellungen.yaml` anpassen |
| Aufnahme ist stumm | Mikrofon-Erlaubnis fehlt, Gain auf null, Kabel, lokale Steuerung aus | erst ohne MIDI prüfen: ein paar Tasten spielen; kommt Ton an (Pegel-LEDs), aber Kunos Akkord bleibt stumm, siehe nächste Zeile |
| Tasten klingen, Kunos MIDI bleibt stumm | USB-MIDI-Strecke hängt, etwa nach einem Wackelkontakt | neu einstecken hilft meist nicht, nur ein **Neustart des Macs** |
| Tasten am Klavier ohne Ton | lokale Steuerung aus (*CP300:* LocalControl Off), Lautstärke, Kopfhörer im Klavier | einschalten, Master Volume aufdrehen, Kopfhörer abziehen, Klavier aus- und einschalten |
| Interface dunkel, nicht im Mac | USB-Kabel des Interfaces fehlt | per USB an den Mac |
| Kurze Lücke in einer Aufnahme | macOS hat die Tonwege umgeschaltet | Fassung einzeln neu aufnehmen (`--serie "A:allein"`) |

## Mit GarageBand

GarageBand kann kein MIDI an ein externes Klavier schicken; es spielt immer Kuno (`kuno.py spielen`). GarageBand nimmt nur auf: Audiospur, Eingang Stereo „1+2“ des Interfaces, Kompressor und Hall auf null, Monitoring aus; danach als WAV exportieren, und `kuno.py aufnahme` macht daraus die MP3. Fehlt GarageBand in der Mikrofon-Liste, GarageBand beenden, neu starten, Aufnahme drücken und erlauben.
