"""Kuno: Chorstimmen aus Noten herausschreiben und als MP3 ausgeben.

Aufruf nur über das Arbeitspferd worker-kuno:
    ~/.aibos/bin/kuno-python kuno.py <befehl> ...

Befehle
    seite   <scan.pdf|bild> <ziel.png>                 Seite als PNG (gedreht wie im PDF)
    zoom    <bild.png> <x0> <y0> <x1> <y1> <ziel.png>  Ausschnitt in Anteilen 0..1, vergrößert
    entwurf <datei.mxl> ...                            Entwurf in Kuno-Notation aus MusicXML (Audiveris)
    pruefen <stueck.md>                                Kuno-Notation prüfen (Taktlängen, Umfang, Ablauf)
    mp3     <stueck.md> --ziel <ordner> [--klang klavier|chor] [--tempo N]
            [--einzaehlen N] [--nur S,A,T,B] [--fassung allein|betont|beide]
            [--hintergrund 0..127]  Lautstärke der übrigen Stimmen (Standard 64)
            [--anschlag 1..127]     Anschlagstärke, weicher = kleiner (Standard 70)
            [--fertig]              direkt in <ziel> statt in <ziel>/Probe/
                                                       je Register SoundFont-MP3s schreiben
                                                       (Proben zum Vorhören in <ziel>/Probe/)
            [--zaehlen <ordner>|Anna|aus] [--zaehlen-laut 0..1]
                                    Zählstimme in Pausen ab halbem Takt (auch bei
                                    klavier und aufnahme; Standard Frontmatter 'zaehlen:')
            Klavierklang: gebunden (jeder Ton klingt 0,06 s in den nächsten hinein)
            und warm (sanfter Tiefpass bei 4 kHz); Chorklang unverändert.
    geraete                                            MIDI-Ausgänge des Macs (eigenes Klavier)
    eingaenge                                          Audio-Eingänge des Macs (Mikrofon, UMC)
    stimme   <ordner> [--eingang Mikrofon] [--tempo 150] [--zahlen 8] [--runden 3] [--roh <wav>]
                                                       eigene Zählroutine aufnehmen: 1 Takt Holzblock,
                                                       dann 3x „eins“ … „acht“ im Tempo zählen →
                                                       <ordner>/<tempo>/1.wav … + zaehlstimme.json
                                                       (Ankerpunkt je Wort); dann --zaehlen <ordner>
    spielen  <stueck.md> --stimme S [--fassung betont|allein] [--geraet <midi-ausgang>]
             [--warten 5] [--hintergrund 64] [--anschlag N] [--tempo N]
                                                       Fassung live auf dem Klavier spielen (MIDI)
    aufnahme <stueck.md> <aufnahme.wav> --stimme S [--fassung betont|allein] --ziel <ordner>
             [--zusatz ""]                             Aufnahme (GarageBand-WAV) → MP3 mit Vorzähler
    klavier  <stueck.md> --serie "S:betont,S:allein,..." --ziel <ordner> [--geraet <midi-ausgang>]
             [--eingang <audio-eingang>] [--hintergrund 64] [--zusatz ""]
                                                       spielt und nimmt selbst auf (ohne GarageBand)

Einstellungen (spielen, klavier): @Data/assistant-kuno/einstellungen.yaml im Projekt,
    flaches YAML, z. B.
        klavier: "CP300 Port2"     Teil des Namens des MIDI-Ausgangs
        eingang: "UMC"             Teil des Namens des Audio-Eingangs
    Optionen gehen vor. Ohne Klavier brechen spielen und klavier ab; mp3 nimmt den SoundFont.

Dateinamen der MP3s: <Register> allein_<Titel>.mp3 und <Register> zus._<Titel>.mp3
    („zus.“ = betont, die übrigen Stimmen klingen leise mit), z. B.
    „Sopran allein_In der Nacht von Bethlehem.mp3“. Zuerst das Register, damit jede Stimme
    ihre Dateien am Handy sofort findet.

Kuno-Notation (Markdown, z. B. @Noten/<Stück>.md):
    ---
    titel: In der Nacht von Bethlehem
    takt: 4/4
    tempo: 150            Viertel je Minute
    anschlag: 70          optional, Anschlagstärke 1..127 (Standard 70)
    einzaehlen: 1         Takte Klick vorweg
    zaehlen: Anna         optional, Zählstimme in Pausen ab halbem Takt (macOS-Stimme; aus = keine)
    ablauf: [Refrain, Strophe x3, Refrain]
    ---
    ## Refrain
    S: A4/4 A4/8 A4/8 A4/4 A4/4 | F#4/2. r/4 |
    A: ...
    T: ...
    B: ...

Töne absolut mit Vorzeichen (C4 = eingestrichenes c, F#4, Bb3), Dauer /1 /2 /4 /8 /16,
Punkte /4. /2.., Haltebogen ~ am Ende (A4/2~ A4/4), Pause r/4, zwei Töne einer Stimme
(divisi) A4+C#5/4. Takte mit |, Kommentare ab %. Mehrere Zeilen derselben Stimme in
einem Abschnitt werden aneinandergehängt. Ein Abschnitt darf mit "auftakt: 1/4" und
"takt: 3/4" eigene Angaben haben (Zeilen direkt unter der Überschrift).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

VOICES = ["S", "A", "T", "B"]
VOICE_NAMES = {"S": "Sopran", "A": "Alt", "T": "Tenor", "B": "Bass"}
PROBE = "Probe"  # Unterordner für SoundFont-Proben (zum Vorhören vor der Klavieraufnahme)


def datei_name(title: str, v: str, fassung: str, zusatz: str = "") -> str:
    """Name einer Übe-MP3: zuerst das Register, dann 'allein' oder 'zus.', dann '_' und der Titel,
    damit jede Sängerin und jeder Sänger am Handy die eigene Stimme sofort findet,
    z. B. 'Sopran allein_In der Nacht von Bethlehem.mp3' und 'Sopran zus._In der Nacht von Bethlehem.mp3'."""
    art = "allein" if fassung == "allein" else "zus."
    return f"{VOICE_NAMES[v]} {art}_{title}{zusatz}.mp3"
VOICE_ALIASES = {"S": "S", "SOPRAN": "S", "A": "A", "ALT": "A", "T": "T", "TENOR": "T",
                 "B": "B", "BASS": "B"}
# übliche Umfänge (MIDI) für die Prüfung, großzügig
RANGES = {"S": (58, 84), "A": (52, 77), "T": (45, 72), "B": (36, 65)}

SOUNDFONT = {
    "name": "GeneralUser-GS.sf2",
    "url": "https://raw.githubusercontent.com/mrbumpy409/GeneralUser-GS/"
           "97049183643d5fc5a9322a69c5b09efb667c6c3a/GeneralUser-GS.sf2",
    "sha256": "9575028c7a1f589f5770fccc8cff2734566af40cd26ed836944e9a5152688cfe",
    "size": 32319396,
}
PROGRAMS = {"klavier": 0, "chor": 52}   # GM: Acoustic Grand Piano, Choir Aahs (0-basiert)
RATE = 44100
LEGATO_KLAVIER = 0.06    # s, so lange klingt ein Klavierton in den nächsten hinein
WARM_KLAVIER_HZ = 4000   # Tiefpass gegen den blechernen Klang (vom User gewählt, Variante C)

NOTE_RE = re.compile(r"^(?P<p>r|[A-Ga-g](?:##|#|bb|b)?-?\d(?:\+[A-Ga-g](?:##|#|bb|b)?-?\d)*)"
                     r"/(?P<d>1|2|4|8|16|32)(?P<dots>\.{0,2})(?P<tie>~?)$")
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11, "H": 11}


class KunoError(Exception):
    pass


# ---------------------------------------------------------------- Einstellungen

EINSTELLUNGEN = Path("@Data/assistant-kuno/einstellungen.yaml")   # relativ zum Projekt


def einstellungen(datei: Path = EINSTELLUNGEN) -> dict[str, str]:
    """Flaches YAML ohne PyYAML: je Zeile 'schlüssel: "wert"', '#' leitet einen Kommentar ein."""
    werte: dict[str, str] = {}
    if not datei.is_file():
        return werte
    for zeile in datei.read_text(encoding="utf-8").splitlines():
        m = re.match(r'^\s*([A-Za-z_][\w-]*)\s*:\s*(?:"([^"]*)"|\'([^\']*)\'|([^#]*?))\s*(?:#.*)?$', zeile)
        if not m:
            continue
        wert = next((g for g in m.groups()[1:] if g is not None), "").strip()
        if wert:
            werte[m.group(1)] = wert
    return werte


def klavier_aus(args) -> tuple[str, str | None]:
    """MIDI-Ausgang und Audio-Eingang: zuerst die Option, dann die Einstellung, sonst keiner."""
    e = einstellungen()
    geraet = getattr(args, "geraet", None) or e.get("klavier")
    eingang = getattr(args, "eingang", None) or e.get("eingang")
    if not geraet:
        raise KunoError(f"Kein eigenes Klavier eingestellt: {EINSTELLUNGEN} nennt kein 'klavier', "
                        "und --geraet fehlt. Ohne Klavier erzeugt 'mp3' die MP3s mit dem SoundFont.")
    return geraet, eingang


# ---------------------------------------------------------------- Notation lesen

def pitch_to_midi(p: str) -> int:
    m = re.match(r"^([A-Ga-gHh])(##|#|bb|b)?(-?\d)$", p)
    if not m:
        raise KunoError(f"Ton nicht lesbar: {p}")
    step, acc, octv = m.group(1).upper(), m.group(2) or "", int(m.group(3))
    alter = {"": 0, "#": 1, "##": 2, "b": -1, "bb": -2}[acc]
    return 12 * (octv + 1) + STEPS[step] + alter


def midi_to_name(n: int) -> str:
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "Bb", "B"]
    return f"{names[n % 12]}{n // 12 - 1}"


@dataclass
class Note:
    pitches: list[int]          # leer = Pause
    dur: Fraction               # in Vierteln
    tie: bool = False


@dataclass
class Section:
    name: str
    takt: Fraction | None = None
    takt_text: str | None = None
    auftakt: Fraction | None = None
    lines: dict[str, list[str]] = field(default_factory=dict)
    measures: dict[str, list[list[Note]]] = field(default_factory=dict)


@dataclass
class Piece:
    meta: dict
    sections: dict[str, Section]
    order: list[str]


def parse_fraction_takt(text: str) -> Fraction:
    m = re.match(r"^\s*(\d+)\s*/\s*(\d+)\s*$", text)
    if not m:
        raise KunoError(f"Taktangabe nicht lesbar: {text}")
    return Fraction(int(m.group(1)) * 4, int(m.group(2)))


def parse_value(v: str):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip() for x in v[1:-1].split(",") if x.strip()]
    return v


def parse_token(tok: str) -> Note:
    m = NOTE_RE.match(tok)
    if not m:
        raise KunoError(f"Zeichen nicht lesbar: {tok!r}")
    d = Fraction(4, int(m.group("d")))
    dots = len(m.group("dots"))
    d = d * (Fraction(3, 2) if dots == 1 else Fraction(7, 4) if dots == 2 else 1)
    p = m.group("p")
    pitches = [] if p == "r" else [pitch_to_midi(x) for x in p.split("+")]
    return Note(pitches, d, bool(m.group("tie")))


def parse_piece(path: Path) -> Piece:
    text = path.read_text(encoding="utf-8")
    meta: dict = {}
    body = text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end < 0:
            raise KunoError("Frontmatter ohne Ende (---)")
        for line in text[3:end].splitlines():
            line = line.split(" #", 1)[0].rstrip()
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = parse_value(v)
        body = text[end + 4:]
    sections: dict[str, Section] = {}
    cur: Section | None = None
    for raw in body.splitlines():
        line = raw.split("%", 1)[0].rstrip()
        if not line.strip():
            continue
        if line.startswith("## "):
            name = line[3:].strip()
            if name in sections:
                raise KunoError(f"Abschnitt doppelt: {name}")
            cur = sections[name] = Section(name)
            continue
        if line.startswith("#"):
            continue
        if cur is None:
            continue
        m = re.match(r"^\s*([A-Za-zäöü]+)\s*:\s*(.*)$", line)
        if not m:
            raise KunoError(f"Zeile nicht lesbar in {cur.name}: {raw}")
        key, val = m.group(1), m.group(2)
        if key.lower() == "takt":
            cur.takt, cur.takt_text = parse_fraction_takt(val), val.strip()
        elif key.lower() == "auftakt":
            a, b = val.strip().split("/")
            cur.auftakt = Fraction(int(a) * 4, int(b))
        elif key.upper() in VOICE_ALIASES:
            cur.lines.setdefault(VOICE_ALIASES[key.upper()], []).append(val)
        else:
            raise KunoError(f"Unbekannte Angabe in {cur.name}: {key}")
    for sec in sections.values():
        for v, parts in sec.lines.items():
            joined = " ".join(parts)
            bars = [b.strip() for b in joined.split("|")]
            if bars and bars[-1] == "":
                bars.pop()
            sec.measures[v] = [[parse_token(t) for t in b.split()] for b in bars]
    order: list[str] = []
    for item in meta.get("ablauf", list(sections)):
        m = re.match(r"^(.*?)\s*(?:x|×)\s*(\d+)$", item)
        name, n = (m.group(1).strip(), int(m.group(2))) if m else (item.strip(), 1)
        if name not in sections:
            raise KunoError(f"Ablauf nennt unbekannten Abschnitt: {name}")
        order += [name] * n
    return Piece(meta, sections, order)


def check_piece(piece: Piece) -> list[str]:
    """Liefert Fehlermeldungen (leer = in Ordnung)."""
    errs: list[str] = []
    takt0 = parse_fraction_takt(piece.meta.get("takt", "4/4"))
    for sec in piece.sections.values():
        takt = sec.takt or takt0
        missing = [v for v in VOICES if v not in sec.measures]
        if missing:
            errs.append(f"{sec.name}: Stimme fehlt: {', '.join(missing)}")
        counts = {v: len(ms) for v, ms in sec.measures.items()}
        if len(set(counts.values())) > 1:
            errs.append(f"{sec.name}: ungleiche Taktzahl: " +
                        ", ".join(f"{v}={n}" for v, n in counts.items()))
        for v, ms in sec.measures.items():
            for i, bar in enumerate(ms):
                total = sum((n.dur for n in bar), Fraction(0))
                want = takt
                if i == 0 and sec.auftakt is not None:
                    want = sec.auftakt
                elif i == len(ms) - 1 and sec.auftakt is not None:
                    want = takt - sec.auftakt
                if total != want:
                    errs.append(f"{sec.name}, {v}, Takt {i + 1}: {fmt_q(total)} statt {fmt_q(want)}")
                for n in bar:
                    for p in n.pitches:
                        lo, hi = RANGES[v]
                        if not lo <= p <= hi:
                            errs.append(f"{sec.name}, {v}, Takt {i + 1}: {midi_to_name(p)} "
                                        f"außerhalb des üblichen Umfangs (Hinweis)")
    return errs


def fmt_q(q: Fraction) -> str:
    return f"{q} Viertel" if q.denominator != 1 else f"{q.numerator} Viertel"


# ---------------------------------------------------------------- Ereignisse

@dataclass
class Event:
    start: Fraction    # Viertel ab Beginn
    dur: Fraction
    midi: int
    voice: str


def build_events(piece: Piece) -> tuple[list[Event], Fraction]:
    events: list[Event] = []
    pos = Fraction(0)
    for name in piece.order:
        sec = piece.sections[name]
        length = Fraction(0)
        for v in VOICES:
            t = pos
            pending: dict[int, Event] = {}
            for bar in sec.measures.get(v, []):
                for n in bar:
                    for p in n.pitches:
                        if p in pending:
                            pending[p].dur += n.dur
                        else:
                            pending[p] = Event(t, n.dur, p, v)
                    for p in list(pending):
                        if p not in n.pitches or not n.tie:
                            events.append(pending.pop(p))
                    t += n.dur
            events.extend(pending.values())
            length = max(length, t - pos)
        pos += length
    events.sort(key=lambda e: (e.start, e.voice))
    return events, pos


# ---------------------------------------------------------------- Klang

def soundfont_path() -> Path:
    base = Path(os.environ.get("AIBOS_MODELS_DIR") or Path.home() / ".aibos/models/worker-kuno")
    base.mkdir(parents=True, exist_ok=True)
    sf = base / SOUNDFONT["name"]
    if sf.exists() and sf.stat().st_size == SOUNDFONT["size"]:
        return sf
    print(f"Lade SoundFont {SOUNDFONT['name']} (32 MB) nach {base} ...", file=sys.stderr)
    tmp = sf.with_suffix(".part")
    h = hashlib.sha256()
    with urllib.request.urlopen(SOUNDFONT["url"]) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            h.update(chunk)
            f.write(chunk)
    if h.hexdigest() != SOUNDFONT["sha256"]:
        tmp.unlink()
        raise KunoError("SoundFont: Prüfsumme stimmt nicht")
    tmp.rename(sf)
    return sf


def warm(audio, fc: float):
    """Sanfter Tiefpass 1. Ordnung bei fc Hz (nullphasig, per FFT): nimmt dem Klavier das Blecherne."""
    import numpy as np

    n = len(audio)
    f = np.fft.rfftfreq(n, 1 / RATE)
    h = 1 / np.sqrt(1 + (f / fc) ** 2)
    return np.stack([np.fft.irfft(np.fft.rfft(audio[:, c]) * h, n) for c in range(2)],
                    axis=1).astype(np.float32)


def ton_zeiten(events: list[Event], sec_per_q: float, offset: float, gap: float):
    """Je Ton (Event, an, aus) in Sekunden. gap > 0 lässt eine Lücke, gap < 0 bindet (Legato).
    Kommt derselbe Ton in derselben Stimme wieder, wird er kurz vorher losgelassen."""
    naechster: list[Fraction | None] = [None] * len(events)
    zuletzt: dict[tuple[str, int], Fraction] = {}
    for i in sorted(range(len(events)), key=lambda i: events[i].start, reverse=True):
        e = events[i]
        naechster[i] = zuletzt.get((e.voice, e.midi))
        zuletzt[(e.voice, e.midi)] = e.start
    out = []
    for i, e in enumerate(events):
        t0 = offset + float(e.start) * sec_per_q
        t1 = offset + float(e.start + e.dur) * sec_per_q - gap
        if naechster[i] is not None:
            t1 = min(t1, offset + float(naechster[i]) * sec_per_q - 0.03)
        out.append((e, t0, max(t0 + 0.05, t1)))
    return out


def render(events: list[Event], total: Fraction, tempo: float, klang: str, levels: dict[str, int],
           count_in: int, beats_per_bar: int, beat_q: Fraction, anschlag: int = 70) -> "numpy.ndarray":
    import numpy as np
    import tinysoundfont

    sec_per_q = 60.0 / tempo
    synth = tinysoundfont.Synth(gain=-3, samplerate=RATE)
    sfid = synth.sfload(str(soundfont_path()))
    pans = {"S": 54, "A": 74, "T": 58, "B": 70}
    for ch, v in enumerate(VOICES):
        synth.program_select(ch, sfid, 0, PROGRAMS[klang])
        synth.control_change(ch, 7, levels.get(v, 0))
        synth.control_change(ch, 10, pans[v])
    synth.program_select(9, sfid, 128, 0, is_drums=True)

    offset = count_in * beats_per_bar * float(beat_q) * sec_per_q
    # Klavier: Legato, jeder Ton klingt etwas in den nächsten hinein; Chor: kleine Lücke
    gap = -LEGATO_KLAVIER if klang == "klavier" else 0.02
    timeline: list[tuple[float, int, int, int, int]] = []   # zeit, art(0 aus,1 an), kanal, ton, vel
    for b in range(count_in * beats_per_bar):
        t = b * float(beat_q) * sec_per_q
        key = 76 if b % beats_per_bar == 0 else 77          # Holzblock hoch / tief
        timeline.append((t, 1, 9, key, 110))
        timeline.append((t + 0.1, 0, 9, key, 0))
    for e, t0, t1 in ton_zeiten(events, sec_per_q, offset, gap):
        ch = VOICES.index(e.voice)
        if levels.get(e.voice, 0) == 0:
            continue
        vel = anschlag if levels[e.voice] >= 100 else round(anschlag * 0.9)
        timeline.append((t0, 1, ch, e.midi, vel))
        timeline.append((t1, 0, ch, e.midi, 0))
    timeline.sort(key=lambda x: (x[0], x[1]))
    end = offset + float(total) * sec_per_q + 2.5

    chunks = []
    done = 0
    for t, kind, ch, key, vel in timeline:
        target = int(t * RATE)
        if target > done:
            chunks.append(np.frombuffer(synth.generate(target - done), dtype=np.float32).copy())
            done = target
        if kind:
            synth.noteon(ch, key, vel)
        else:
            synth.noteoff(ch, key)
    tail = int(end * RATE) - done
    if tail > 0:
        chunks.append(np.frombuffer(synth.generate(tail), dtype=np.float32).copy())
    audio = np.concatenate(chunks).reshape(-1, 2)
    if klang == "klavier":
        audio = warm(audio, WARM_KLAVIER_HZ)
    peak = float(np.max(np.abs(audio))) or 1.0
    return audio * (0.89 / peak)


def write_mp3(audio, path: Path, rate: int = RATE) -> None:
    import lameenc
    import numpy as np

    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    enc = lameenc.Encoder()
    enc.set_bit_rate(128)
    enc.set_in_sample_rate(rate)
    enc.set_channels(2)
    enc.set_quality(2)
    data = enc.encode(pcm) + enc.flush()
    path.write_bytes(bytes(data))


# ---------------------------------------------------------------- Mitzählen in Pausen

ZAHLWORTE = ["eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn",
             "elf", "zwölf"]
SAY = "/usr/bin/say"      # Sprachausgabe von macOS (Systemprogramm, fester Pfad)
ZAEHLEN_LAUT = 0.3        # Spitze der Zählstimme (Musik: 0.89); „leise, aber hörbar“


def zaehl_zeiten(piece: Piece, v: str, beats: int, beat_q: Fraction) -> list[tuple[Fraction, int]]:
    """(Zeit in Vierteln, Schlagzahl im Takt) für jeden Schlag in Pausen der Stimme v, die
    mindestens einen halben Takt lang sind (über Taktstriche hinweg). Pausen nach dem letzten
    Ton des Stücks werden nicht gezählt."""
    takt = beats * beat_q
    laeufe: list[list] = []                       # [anfang, ende, [(zeit, zahl), ...]]
    cur: list | None = None
    letzter_ton = Fraction(0)
    pos = Fraction(0)
    for name in piece.order:
        sec = piece.sections[name]
        sec_takt = sec.takt or takt
        t = pos
        for i, bar in enumerate(sec.measures.get(v, [])):
            blen = sum((n.dur for n in bar), Fraction(0))
            bstart = t + blen - sec_takt if (i == 0 and blen < sec_takt) else t   # Auftakt
            for n in bar:
                if n.pitches:
                    if cur:
                        laeufe.append(cur)
                        cur = None
                    letzter_ton = t + n.dur
                else:
                    if cur is None:
                        cur = [t, t + n.dur, []]
                    cur[1] = t + n.dur
                    k = -((bstart - t) // beat_q)     # erster Schlag ab t (aufgerundet)
                    while (bt := bstart + k * beat_q) < t + n.dur:
                        cur[2].append((bt, int(k) % beats + 1))
                        k += 1
                t += n.dur
        pos += max((sum((n.dur for bar in ms for n in bar), Fraction(0))
                    for ms in sec.measures.values()), default=Fraction(0))
    if cur:
        laeufe.append(cur)
    return [z for a, e, zs in laeufe if e - a >= takt / 2 and a < letzter_ton for z in zs]


def zaehlstimme_name(stimme: str) -> str:
    """Name einer deutschen macOS-Stimme: 'Reed' → 'Reed (Deutsch (Deutschland))'."""
    import subprocess

    r = subprocess.run([SAY, "-v", "?"], capture_output=True, text=True)
    namen = [z.split("  ")[0].strip() for z in r.stdout.splitlines() if " de_" in z]
    for n in namen:
        if n.lower() == stimme.lower() or n.lower().startswith(stimme.lower() + " ("):
            return n
    raise KunoError(f"keine deutsche Stimme '{stimme}'; vorhanden: {', '.join(namen) or 'keine'}")


def sprech_clips(stimme: str, rate: int, tempo: float = 0) -> tuple[dict, dict]:
    """Zahlwörter als Audio und ihr Ankerpunkt (Sekunde des Schlags im Wort): aus der eigenen
    Zählroutine (Ordner mit Unterordnern je Tempo, aufgenommen mit 'stimme'; genommen wird das
    nächstliegende Tempo) oder von einer macOS-Stimme (Anker 0)."""
    import json
    import subprocess
    import tempfile

    import numpy as np

    ordner = Path(stimme).expanduser()
    if ordner.is_dir():
        saetze = [d for d in ordner.iterdir() if (d / "zaehlstimme.json").exists()]
        if (ordner / "zaehlstimme.json").exists():
            saetze.append(ordner)
        if not saetze:
            raise KunoError(f"im Ordner {ordner} keine Zählroutine (zaehlstimme.json); mit 'stimme' aufnehmen")
        info = {d: json.loads((d / "zaehlstimme.json").read_text()) for d in saetze}
        satz = min(saetze, key=lambda d: abs(float(info[d]["tempo"]) - tempo))
        clips, anker = {}, {}
        for f in satz.glob("*.wav"):
            if f.stem.isdigit():
                a, r = lies_wav(f)
                if r != rate:
                    raise KunoError(f"{f}: {r} Hz statt {rate} Hz")
                clips[int(f.stem)] = a
                anker[int(f.stem)] = float(info[satz]["anker"].get(f.stem, 0))
        return clips, anker

    name = zaehlstimme_name(stimme)
    clips = {}
    with tempfile.TemporaryDirectory() as d:
        for i, wort in enumerate(ZAHLWORTE, 1):
            f = Path(d) / f"{i}.wav"
            r = subprocess.run([SAY, "-v", name, "-r", "180", "-o", str(f), "--file-format=WAVE",
                                f"--data-format=LEI16@{rate}", wort], capture_output=True, text=True)
            if r.returncode or not f.exists():
                raise KunoError(f"Sprachausgabe ({name}) geht nicht: {r.stderr.strip()}")
            a, _ = lies_wav(f)
            env = np.max(np.abs(a), axis=1)
            laut = np.nonzero(env > 0.03 * (env.max() or 1))[0]
            clips[i] = a[laut[0]:laut[-1] + 1] if len(laut) else a
    return clips, {i: 0.0 for i in clips}


def zaehlen_mischen(audio, rate: int, zeiten: list[tuple[Fraction, int]], sec_per_q: float,
                    offset: float, beat_q: Fraction, stimme: str | None, laut: float = ZAEHLEN_LAUT):
    """Zählstimme leise in die Pausen mischen, der Ankerpunkt jedes Wortes genau auf dem Schlag;
    ein Wort endet spätestens, wo das nächste beginnt. offset = Sekunde, an der die Musik beginnt."""
    import numpy as np

    if not stimme or not zeiten:
        return audio
    clips, anker = sprech_clips(stimme, rate, 60.0 / sec_per_q)
    fehlt = sorted({z for _, z in zeiten} - set(clips))
    if fehlt:
        raise KunoError(f"Zählstimme {stimme}: es fehlen die Zahlen {', '.join(map(str, fehlt))}")
    beat = float(beat_q) * sec_per_q
    out = audio.astype(np.float64).copy()
    pegel = laut / max(float(np.max(np.abs(c))) or 1.0 for c in clips.values())   # gleiche Verhältnisse
    for i, (q, zahl) in enumerate(zeiten):
        schlag = offset + float(q) * sec_per_q
        beginn = schlag - anker[zahl]
        frei = beat + 0.25                                   # ohne Nachfolger: etwas ausklingen lassen
        if i + 1 < len(zeiten):
            # bis kurz vor den Schlag (Vokal) des nächsten Wortes; dessen Anlaut darf sich mit dem
            # Ausklang überlappen, so wie beim Zählen im Fluss („sechs“ → „eins“)
            q2, _ = zeiten[i + 1]
            frei = offset + float(q2) * sec_per_q - 0.02 - beginn
        c = clips[zahl][: max(1, int(frei * rate))].astype(np.float64) * pegel
        fade = min(len(c), int(0.03 * rate))
        c[-fade:] *= np.linspace(1, 0, fade)[:, None]
        s = int(beginn * rate)
        if s < 0:
            c, s = c[-s:], 0
        e = min(len(out), s + len(c))
        if e > s:
            out[s:e] += c[:e - s]
    peak = float(np.max(np.abs(out))) or 1.0
    return out * (0.95 / peak) if peak > 0.95 else out


def zaehl_einstellung(piece: Piece, args) -> str | None:
    """Zählstimme aus --zaehlen oder Frontmatter 'zaehlen:'; 'aus'/'nein' = keine."""
    w = getattr(args, "zaehlen", None) or piece.meta.get("zaehlen")
    if not w or str(w).strip().lower() in ("aus", "nein", "false", "none"):
        return None
    w = str(w).strip().strip("\"'")
    if "/" in w and not Path(w).expanduser().is_absolute():   # Ordner relativ zur Vault-Wurzel
        for basis in [Path.cwd(), *Path(args.datei).resolve().parents]:
            if (basis / w).is_dir():
                return str(basis / w)
        raise KunoError(f"Ordner der Zählstimme nicht gefunden: {w}")
    return w


# ---------------------------------------------------------------- eigenes Klavier (MIDI, Aufnahme)

class CoreMidi:
    """MIDI-Ausgänge des Macs über CoreMIDI (nur ctypes, keine Pakete)."""

    def __init__(self):
        import ctypes as ct
        self.ct = ct
        cm = ct.cdll.LoadLibrary("/System/Library/Frameworks/CoreMIDI.framework/CoreMIDI")
        cf = ct.cdll.LoadLibrary("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        cm.MIDIGetNumberOfDestinations.restype = ct.c_ulong
        cm.MIDIGetDestination.argtypes = [ct.c_ulong]
        cm.MIDIGetDestination.restype = ct.c_uint32
        cm.MIDIObjectGetStringProperty.argtypes = [ct.c_uint32, ct.c_void_p, ct.POINTER(ct.c_void_p)]
        cm.MIDIObjectGetStringProperty.restype = ct.c_int32
        cm.MIDIClientCreate.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.POINTER(ct.c_uint32)]
        cm.MIDIClientCreate.restype = ct.c_int32
        cm.MIDIOutputPortCreate.argtypes = [ct.c_uint32, ct.c_void_p, ct.POINTER(ct.c_uint32)]
        cm.MIDIOutputPortCreate.restype = ct.c_int32
        cm.MIDISend.argtypes = [ct.c_uint32, ct.c_uint32, ct.c_void_p]
        cm.MIDISend.restype = ct.c_int32
        cf.CFStringCreateWithCString.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_uint32]
        cf.CFStringCreateWithCString.restype = ct.c_void_p
        cf.CFStringGetCString.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_long, ct.c_uint32]
        cf.CFStringGetCString.restype = ct.c_bool
        cf.CFRelease.argtypes = [ct.c_void_p]
        self.cm, self.cf = cm, cf
        self.utf8 = 0x08000100
        self.port = None
        self.ziel = None

    def ziele(self) -> list[tuple[str, int]]:
        ct, cm, cf = self.ct, self.cm, self.cf
        anzahl = cm.MIDIGetNumberOfDestinations()   # startet CoreMIDI; erst danach gelten die Konstanten
        key = ct.c_void_p.in_dll(cm, "kMIDIPropertyDisplayName").value
        out = []
        for i in range(anzahl):
            ref = cm.MIDIGetDestination(i)
            s = ct.c_void_p()
            name = f"Ziel {i}"
            if cm.MIDIObjectGetStringProperty(ref, key, ct.byref(s)) == 0 and s.value:
                buf = ct.create_string_buffer(256)
                if cf.CFStringGetCString(s, buf, 256, self.utf8):
                    name = buf.value.decode("utf-8", "replace")
                cf.CFRelease(s)
            out.append((name, ref))
        return out

    def oeffnen(self, ref: int) -> None:
        ct, cm, cf = self.ct, self.cm, self.cf
        name = cf.CFStringCreateWithCString(None, b"Kuno", self.utf8)
        client, port = ct.c_uint32(), ct.c_uint32()
        if cm.MIDIClientCreate(name, None, None, ct.byref(client)) != 0:
            raise KunoError("CoreMIDI: Client lässt sich nicht anlegen")
        if cm.MIDIOutputPortCreate(client, name, ct.byref(port)) != 0:
            raise KunoError("CoreMIDI: Ausgang lässt sich nicht anlegen")
        self.port, self.ziel = port.value, ref

    def senden(self, *data: int) -> None:
        import struct
        # MIDIPacketList (pack 4): numPackets, timeStamp (0 = sofort), length, data
        pkt = struct.pack("<IQH", 1, 0, len(data)) + bytes(data)
        buf = self.ct.create_string_buffer(pkt, 64)
        self.cm.MIDISend(self.port, self.ziel, self.ct.cast(buf, self.ct.c_void_p))


def zeitmass(piece: Piece, args) -> tuple[float, int, int, int, Fraction]:
    """tempo, anschlag, einzählen (Takte), Schläge je Takt, Schlag in Vierteln."""
    tempo = float(args.tempo or piece.meta.get("tempo", 80))
    anschlag = max(1, min(127, int(args.anschlag or piece.meta.get("anschlag", 70))))
    count_in = int(args.einzaehlen if args.einzaehlen is not None else piece.meta.get("einzaehlen", 1))
    num, den = (int(x) for x in str(piece.meta.get("takt", "4/4")).split("/"))
    return tempo, anschlag, count_in, num, Fraction(4, den)


def cmd_geraete(args) -> int:
    ziele = CoreMidi().ziele()
    if not ziele:
        print("Keine MIDI-Ausgänge gefunden (Klavier per USB angeschlossen und eingeschaltet?)")
    for name, _ in ziele:
        print(name)
    return 0


def lies_wav(path: Path):
    import wave

    import numpy as np

    with wave.open(str(path)) as w:
        ch, sw, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if sw == 2:
        a = np.frombuffer(raw, "<i2") / 32768.0
    elif sw == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        a = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        a = np.where(a >= 1 << 23, a - (1 << 24), a) / float(1 << 23)
    elif sw == 4:
        a = np.frombuffer(raw, "<i4") / 2.0 ** 31
    else:
        raise KunoError(f"WAV mit {sw * 8} Bit wird nicht unterstützt")
    a = a.reshape(-1, ch)
    a = np.repeat(a, 2, axis=1) if ch == 1 else a[:, :2]
    return a.astype(np.float32), rate


def holzblock(count_in: int, beats: int, beat_q: Fraction, sec_per_q: float, rate: int, laenge: int):
    """Der gewohnte Vorzähler (Holzblock) als Audio, laenge Samples."""
    import numpy as np
    import tinysoundfont

    synth = tinysoundfont.Synth(gain=-3, samplerate=rate)
    sfid = synth.sfload(str(soundfont_path()))
    synth.program_select(9, sfid, 128, 0, is_drums=True)
    tl = []
    for b in range(count_in * beats):
        t = b * float(beat_q) * sec_per_q
        key = 76 if b % beats == 0 else 77
        tl += [(t, 1, key), (t + 0.1, 0, key)]
    chunks, done = [], 0
    for t, art, key in sorted(tl):
        target = min(int(t * rate), laenge)
        if target > done:
            chunks.append(np.frombuffer(synth.generate(target - done), dtype=np.float32).copy())
            done = target
        synth.noteon(9, key, 110) if art else synth.noteoff(9, key)
    if laenge > done:
        chunks.append(np.frombuffer(synth.generate(laenge - done), dtype=np.float32).copy())
    return np.concatenate(chunks).reshape(-1, 2)[:laenge]


def klavier_folge(piece: Piece, v: str, fassung: str, anschlag: int, hintergrund: int,
                  tempo: float, count_in: int, beats: int, beat_q: Fraction):
    """MIDI-Folge (zeit, art, taste, anschlag) für eine Fassung am eigenen Klavier und ihre Dauer."""
    events, total = build_events(piece)
    sec_per_q = 60.0 / tempo
    offset = count_in * beats * float(beat_q) * sec_per_q
    leise = max(1, round(anschlag * hintergrund / 127))
    tl: list[tuple[float, int, int, int]] = []
    for b in range(count_in * beats):             # Vorzähler: kurze, leise Töne ganz oben
        t = b * float(beat_q) * sec_per_q
        key = 108 if b % beats == 0 else 103
        tl += [(t, 1, key, 55), (t + 0.08, 0, key, 0)]
    for e, t0, t1 in ton_zeiten(events, sec_per_q, offset, -LEGATO_KLAVIER):
        if e.voice != v and fassung == "allein":
            continue
        tl += [(t0, 1, e.midi, anschlag if e.voice == v else leise), (t1, 0, e.midi, 0)]
    tl.sort(key=lambda x: (x[0], x[1], -x[3]))
    return tl, offset + float(total) * sec_per_q


def midi_oeffnen(geraet: str) -> CoreMidi:
    midi = CoreMidi()
    ziele = midi.ziele()
    passend = [z for z in ziele if geraet.lower() in z[0].lower()]
    if not passend:
        raise KunoError(f"kein MIDI-Ausgang mit '{geraet}'; vorhanden: "
                        + (", ".join(n for n, _ in ziele) or "keiner"))
    midi.oeffnen(passend[0][1])
    midi.name = passend[0][0]
    return midi


def abspielen(midi: CoreMidi, tl, warten: float) -> None:
    import time

    start = time.perf_counter() + warten
    gedrueckt: dict[int, int] = {}                # Taste -> wie viele Stimmen sie halten
    zuletzt_an: dict[int, float] = {}
    try:
        for t, art, key, vel in tl:
            while (rest := start + t - time.perf_counter()) > 0:
                time.sleep(rest - 0.002 if rest > 0.003 else 0)
            if art:
                n = gedrueckt.get(key, 0)
                gedrueckt[key] = n + 1
                if n and zuletzt_an.get(key) == t:    # Unisono: dieselbe Taste nur einmal anschlagen
                    continue
                zuletzt_an[key] = t
                midi.senden(0x90, key, vel)
            else:
                gedrueckt[key] = max(0, gedrueckt.get(key, 0) - 1)
                if gedrueckt[key] == 0:
                    midi.senden(0x80, key, 0)
    finally:
        midi.senden(0xB0, 64, 0)
        midi.senden(0xB0, 123, 0)                 # alle Töne aus


def cmd_spielen(args) -> int:
    import time

    piece = parse_piece(Path(args.datei))
    if [e for e in check_piece(piece) if not e.endswith("(Hinweis)")]:
        raise KunoError("Notation hat Fehler; erst mit 'pruefen' beheben")
    tempo, anschlag, count_in, beats, beat_q = zeitmass(piece, args)
    v = VOICE_ALIASES[args.stimme.strip().upper()]
    tl, dauer = klavier_folge(piece, v, args.fassung, anschlag, args.hintergrund,
                              tempo, count_in, beats, beat_q)
    geraet, _ = klavier_aus(args)
    midi = midi_oeffnen(geraet)
    print(f"Spiele {VOICE_NAMES[v]} {args.fassung} auf {midi.name}: {dauer:.0f} s, "
          f"Start in {args.warten:.0f} s – jetzt in GarageBand auf Aufnahme drücken.", flush=True)
    abspielen(midi, tl, args.warten)
    time.sleep(2.5)
    print("Fertig – Aufnahme in GarageBand stoppen und als WAV exportieren.")
    return 0


class CoreAudioAufnahme:
    """Nimmt von einem Audio-Eingang (z. B. UMC202HD) auf: CoreAudio/AudioQueue über ctypes,
    16 Bit Stereo. Braucht die Mikrofon-Erlaubnis von macOS für das aufrufende Programm."""

    def __init__(self, geraet: str | None, rate: int = RATE):
        import ctypes as ct
        import struct
        self.ct, self.rate = ct, rate
        at = ct.cdll.LoadLibrary("/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox")
        ca = ct.cdll.LoadLibrary("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")
        cf = ct.cdll.LoadLibrary("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        self.at, self.ca, self.cf = at, ca, cf
        cf.CFStringGetCString.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_long, ct.c_uint32]
        cf.CFStringGetCString.restype = ct.c_bool
        ca.AudioObjectGetPropertyDataSize.argtypes = [ct.c_uint32, ct.c_void_p, ct.c_uint32, ct.c_void_p,
                                                      ct.POINTER(ct.c_uint32)]
        ca.AudioObjectGetPropertyData.argtypes = [ct.c_uint32, ct.c_void_p, ct.c_uint32, ct.c_void_p,
                                                  ct.POINTER(ct.c_uint32), ct.c_void_p]

        def fcc(s):
            return struct.unpack(">I", s.encode())[0]

        def adr(sel, scope="glob"):
            return ct.create_string_buffer(struct.pack("<III", fcc(sel), fcc(scope), 0), 12)

        def eigenschaft(obj, sel, scope="glob"):
            a, size = adr(sel, scope), ct.c_uint32()
            if ca.AudioObjectGetPropertyDataSize(obj, a, 0, None, ct.byref(size)):
                return b""
            buf = ct.create_string_buffer(size.value)
            if ca.AudioObjectGetPropertyData(obj, a, 0, None, ct.byref(size), buf):
                return b""
            return buf.raw[:size.value]

        def text(obj, sel):
            raw = eigenschaft(obj, sel)
            if len(raw) != 8:
                return ""
            out = ct.create_string_buffer(512)
            cf.CFStringGetCString(ct.c_void_p(struct.unpack("<Q", raw)[0]), out, 512, 0x08000100)
            return out.value.decode("utf-8", "replace")

        raw = eigenschaft(1, "dev#")                  # 1 = kAudioObjectSystemObject
        geraete = []
        for (dev,) in struct.iter_unpack("<I", raw):
            konf = eigenschaft(dev, "slay", "inpt")   # Eingangs-Streams: AudioBufferList
            kanaele = 0
            if len(konf) >= 4:
                n = struct.unpack_from("<I", konf, 0)[0]
                kanaele = sum(struct.unpack_from("<I", konf, 8 + 16 * i)[0] for i in range(n))
            if kanaele:
                geraete.append((text(dev, "lnam"), text(dev, "uid "), kanaele))
        self.geraete = geraete
        if geraet is None:                            # nur auflisten
            return
        passend = [g for g in geraete if geraet.lower() in g[0].lower()]
        if not passend:
            raise KunoError(f"kein Audio-Eingang mit '{geraet}'; vorhanden: "
                            + (", ".join(g[0] for g in geraete) or "keiner"))
        self.name, self.uid, _ = passend[0]

    def __enter__(self):
        import ctypes as ct
        import struct
        at, cf = self.at, self.cf
        fmt = ct.create_string_buffer(struct.pack("<dIIIIIIII", float(self.rate), 0x6C70636D, 0xC,
                                                  4, 1, 4, 2, 16, 0), 40)
        self.daten: list[bytes] = []
        CB = ct.CFUNCTYPE(None, ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_uint32, ct.c_void_p)

        def rueckruf(user, queue, buf, zeit, n, desc):
            size = ct.c_uint32.from_address(buf + 16).value
            data = ct.c_void_p.from_address(buf + 8).value
            if size and self.laeuft:
                self.daten.append(ct.string_at(data, size))
            if self.laeuft:
                at.AudioQueueEnqueueBuffer(queue, buf, 0, None)

        self.cb = CB(rueckruf)
        at.AudioQueueNewInput.argtypes = [ct.c_void_p, CB, ct.c_void_p, ct.c_void_p, ct.c_void_p,
                                          ct.c_uint32, ct.POINTER(ct.c_void_p)]
        at.AudioQueueNewInput.restype = ct.c_int32
        at.AudioQueueSetProperty.argtypes = [ct.c_void_p, ct.c_uint32, ct.c_void_p, ct.c_uint32]
        at.AudioQueueAllocateBuffer.argtypes = [ct.c_void_p, ct.c_uint32, ct.POINTER(ct.c_void_p)]
        at.AudioQueueEnqueueBuffer.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_uint32, ct.c_void_p]
        at.AudioQueueStart.argtypes = [ct.c_void_p, ct.c_void_p]
        at.AudioQueueStop.argtypes = [ct.c_void_p, ct.c_bool]
        at.AudioQueueDispose.argtypes = [ct.c_void_p, ct.c_bool]
        cf.CFStringCreateWithCString.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_uint32]
        cf.CFStringCreateWithCString.restype = ct.c_void_p
        self.queue = ct.c_void_p()
        err = at.AudioQueueNewInput(fmt, self.cb, None, None, None, 0, ct.byref(self.queue))
        if err:
            raise KunoError(f"Aufnahme lässt sich nicht starten (CoreAudio {err})")
        uid = ct.c_void_p(cf.CFStringCreateWithCString(None, self.uid.encode(), 0x08000100))
        err = at.AudioQueueSetProperty(self.queue, 0x61716364, ct.byref(uid), 8)   # 'aqcd' Gerät
        if err:
            raise KunoError(f"Audio-Eingang {self.name} lässt sich nicht wählen (CoreAudio {err})")
        self.laeuft = True
        for _ in range(4):
            b = ct.c_void_p()
            at.AudioQueueAllocateBuffer(self.queue, self.rate // 10 * 4, ct.byref(b))
            at.AudioQueueEnqueueBuffer(self.queue, b, 0, None)
        err = at.AudioQueueStart(self.queue, None)
        if err:
            raise KunoError(f"Aufnahme startet nicht (CoreAudio {err}); Mikrofon-Erlaubnis?")
        return self

    def __exit__(self, *exc):
        self.laeuft = False
        self.at.AudioQueueStop(self.queue, True)
        self.at.AudioQueueDispose(self.queue, True)
        return False

    def audio(self):
        import numpy as np
        a = np.frombuffer(b"".join(self.daten), "<i2").reshape(-1, 2) / 32768.0
        return a.astype(np.float32)


def zu_mp3(audio, rate: int, piece: Piece, src: Path, v: str, fassung: str, ziel: Path, zusatz: str,
           tempo: float, count_in: int, beats: int, beat_q: Fraction, zaehlen: str | None = None,
           laut: float = ZAEHLEN_LAUT) -> tuple[Path, float, float]:
    """Aufnahme ab dem Vorzähler schneiden, Holzblock-Vorzähler davor, Zählstimme in die Pausen,
    als MP3 schreiben."""
    import numpy as np

    sec_per_q = 60.0 / tempo
    offset = int(count_in * beats * float(beat_q) * sec_per_q * rate)
    env = np.max(np.abs(audio), axis=1)
    peak = float(env.max()) if len(env) else 0.0
    if peak < 1e-3:
        raise KunoError("Aufnahme ist stumm (Kabel, Gain am Interface oder Mikrofon-Erlaubnis von macOS?)")
    ruhe = float(np.percentile(env[: max(1, int(0.3 * rate))], 99))
    schwelle = max(4 * ruhe, 0.02 * peak)
    klingt = np.nonzero(env > schwelle)[0]
    erster = int(klingt[0])                         # erster Vorzähler-Ton
    beginn = erster + offset - int(0.005 * rate)  # Musik beginnt einen Takt später
    ende = min(len(audio), int(klingt[-1]) + int(2.5 * rate))
    if beginn >= ende:
        raise KunoError("in der Aufnahme nach dem Vorzähler keine Musik gefunden")
    musik = audio[beginn:ende].astype(np.float64)
    musik *= 0.89 / (float(np.max(np.abs(musik))) or 1.0)
    fade = min(len(musik), int(0.5 * rate))
    musik[-fade:] *= np.linspace(1, 0, fade)[:, None]
    klick = holzblock(count_in, beats, beat_q, sec_per_q, rate, beginn - erster).astype(np.float64)
    klick *= 0.6 / (float(np.max(np.abs(klick))) or 1.0)
    out = np.concatenate([klick, musik])
    out = zaehlen_mischen(out, rate, zaehl_zeiten(piece, v, beats, beat_q), sec_per_q,
                          len(klick) / rate + 0.005, beat_q, zaehlen, laut)
    title = piece.meta.get("titel") or src.stem
    ziel.mkdir(parents=True, exist_ok=True)
    path = ziel / datei_name(title, v, fassung, zusatz)
    write_mp3(out, path, rate)
    return path, erster / rate, peak


def cmd_aufnahme(args) -> int:
    src = Path(args.datei)
    piece = parse_piece(src)
    tempo, _, count_in, beats, beat_q = zeitmass(piece, args)
    v = VOICE_ALIASES[args.stimme.strip().upper()]
    audio, rate = lies_wav(Path(args.wav))
    path, ab, _ = zu_mp3(audio, rate, piece, src, v, args.fassung, Path(args.ziel), args.zusatz,
                         tempo, count_in, beats, beat_q, zaehl_einstellung(piece, args), args.zaehlen_laut)
    print(f"{path}  ({path.stat().st_size // 1024} KB; Vorzähler ab {ab:.2f} s der Aufnahme)")
    return 0


def cmd_eingaenge(args) -> int:
    for name, _, k in CoreAudioAufnahme(None).geraete:
        print(f"{name}  ({k} Kanäle)")
    return 0


def schreibe_wav(path: Path, audio, rate: int) -> None:
    import wave

    import numpy as np

    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())


def klick_lage(aufnahme, klick, rate: int) -> int:
    """Sample, an dem der abgespielte Vorzähler in der Aufnahme beginnt (Kreuzkorrelation)."""
    import numpy as np

    n = min(len(aufnahme), len(klick) + int(1.0 * rate))
    a, k = aufnahme[:n], klick[:, 0].astype(np.float64)
    m = 1 << int(np.ceil(np.log2(len(a) + len(k))))
    kor = np.fft.irfft(np.fft.rfft(a, m) * np.conj(np.fft.rfft(k, m)), m)[: n]
    return int(np.argmax(kor))


def cmd_stimme(args) -> int:
    """Eigene Zählroutine aufnehmen: ein Takt Holzblock, dann zählt der User im Tempo mehrmals
    'eins' … 'acht'; Kuno legt das Schlagraster hindurch und schneidet jedes Wort mit seinem
    Ankerpunkt (Lage des Schlags im Wort) aus. Ergebnis: <ordner>/<tempo>/1.wav … und zaehlstimme.json."""
    import json
    import subprocess
    import tempfile
    import time

    import numpy as np

    n, runden, tempo = args.zahlen, args.runden, args.tempo
    beat = 60.0 / tempo
    ziel = Path(args.ziel) / f"{tempo:g}"
    ziel.mkdir(parents=True, exist_ok=True)
    roh = Path(args.roh) if args.roh else ziel / "aufnahme-roh.wav"
    klick = holzblock(1, n, Fraction(1), beat, RATE, int(n * beat * RATE))
    klick *= 0.5 / (float(np.max(np.abs(klick))) or 1.0)
    if args.roh:
        a, rate = lies_wav(roh)
    else:
        rec = CoreAudioAufnahme(args.eingang)
        dauer = (2.5 + runden) * n * beat + 2.0          # Luft für späten Einsatz, ruhigeres Zählen
        print(f"Aufnahme von {rec.name}, {dauer:.0f} s: nach {n} Holzblock-Schlägen im Tempo {tempo:g} "
              f"{runden}-mal „{ZAHLWORTE[0]}“ bis „{ZAHLWORTE[n - 1]}“ zählen, ohne Pause.", flush=True)
        with tempfile.TemporaryDirectory() as d:
            kw = Path(d) / "klick.wav"
            schreibe_wav(kw, klick, RATE)
            with rec:
                time.sleep(0.3)
                subprocess.run(["/usr/bin/afplay", str(kw)])
                time.sleep(dauer - n * beat - 0.3)
        a, rate = rec.audio(), rec.rate
        schreibe_wav(roh, a, rate)
    a = a.astype(np.float64)
    mono = a[:, int(np.argmax(np.sum(a ** 2, axis=0)))]
    k0 = klick_lage(mono, klick, rate)
    soll = n * runden
    sb = beat * rate                                                  # Samples je Schlag (Vorgabe)
    fen = int(0.01 * rate)
    env = np.sqrt(np.convolve(mono ** 2, np.ones(fen) / fen, mode="same"))
    ruhe = float(np.percentile(env, 20))
    nach = k0 + int((n - 1) * sb + 0.2 * rate)                       # nach dem letzten Klick
    if nach >= len(env):
        raise KunoError(f"nach dem Vorzähler nichts aufgenommen (Rohaufnahme: {roh})")
    laut = np.nonzero(env[nach:] > 0.25 * float(env[nach:].max()))[0]
    if not len(laut):
        raise KunoError(f"nach dem Vorzähler kein Zählen gefunden (Rohaufnahme: {roh})")
    t0 = nach + int(laut[0])                                          # erster Einsatz des Users
    # Einsatz-Stärke (Anstieg der Hüllkurve) in 5-ms-Schritten
    hop = int(0.005 * rate)
    e5 = env[t0 - int(0.1 * rate)::hop]
    on = np.convolve(np.maximum(0, np.diff(e5, prepend=e5[0])), np.ones(3) / 3, mode="same")
    # Puls des Users: Autokorrelation der Einsätze im Bereich 0,75–1,35 Schläge der Vorgabe
    ac = np.correlate(on, on, "full")[len(on) - 1:]
    lo, hi = int(0.75 * beat / 0.005), int(1.35 * beat / 0.005)
    per = (lo + int(np.argmax(ac[lo:hi]))) * 0.005 * rate             # Samples je Schlag (gezählt)
    # Lage des Rasters: Phase mit der größten Einsatz-Stärke auf allen Schlägen
    def guete(phase):
        idx = ((phase + np.arange(soll) * per) / hop).astype(int)
        idx = idx[(idx >= 0) & (idx < len(on))]
        return float(np.sum(on[idx]))
    phasen = np.arange(0, int(0.8 * per), hop)
    phase = int(phasen[int(np.argmax([guete(p) for p in phasen]))])
    basis = t0 - int(0.1 * rate)
    grob = basis + phase + np.arange(soll) * per
    if grob[-1] + 0.5 * per >= len(env):
        raise KunoError(f"Aufnahme endet vor dem {soll}. Wort (zu spät begonnen oder langsamer gezählt?); "
                        f"bitte noch einmal (Rohaufnahme: {roh})")
    # je Schlag der genaue Einsatz in der Nähe; dann ein gerades Raster hindurch
    punkte = []
    for g in grob:
        a0, a1 = int((g - 0.25 * per - basis) / hop), int((g + 0.25 * per - basis) / hop)
        a0 = max(a0, 0)
        punkte.append(basis + (a0 + int(np.argmax(on[a0:a1]))) * hop)
    k = np.arange(soll)
    steig, achse = np.polyfit(k, np.array(punkte, dtype=float), 1)
    gemessen = 60.0 * rate / steig
    raster = achse + steig * k
    abw = (np.array(punkte) - raster) / rate * 1000
    for i, r in enumerate(raster):
        if float(env[int(r):int(r + 0.3 * steig)].max()) < 6 * ruhe:
            raise KunoError(f"auf Schlag {i + 1} von {soll} ({ZAHLWORTE[i % n]}) ist nichts zu hören; "
                            f"bitte noch einmal (Rohaufnahme: {roh})")
    # Grenzen: leisester Punkt zwischen zwei Schlägen (Anlaute wie f, s, z liegen kurz vor dem Schlag)
    punkt = np.array(punkte, dtype=float)                             # Schlagpunkt je Wort, wie gesprochen
    spek = np.fft.rfft(mono)
    spek[np.fft.rfftfreq(len(mono), 1 / rate) < 2500] = 0           # Reibelaute f, s, z, ch
    hell = np.sqrt(np.convolve(np.fft.irfft(spek, len(mono)) ** 2, np.ones(fen) / fen, mode="same"))
    sprache = env / (float(env.max()) or 1) + hell / (float(hell.max()) or 1)
    grenzen = []
    for i in range(soll - 1):
        g0, g1 = int(punkt[i + 1] - 0.45 * steig), int(punkt[i + 1] - 0.02 * steig)   # zweisilbige
        # Wörter („sie-ben“) reichen weit in den nächsten Schlag; die Grenze liegt kurz vor ihm
        leise = sprache[g0:g1] <= float(sprache[g0:g1].min()) + 0.03    # Anfang der Stille davor,
        grenzen.append(g0 + int(np.argmax(leise)))                       # damit f, s, z dabei sind
    anfang = int(punkt[0] - 0.05 * steig)
    while anfang > punkt[0] - 0.3 * steig and env[anfang - 1] > 2.5 * ruhe:
        anfang -= 1
    ende = int(punkt[-1] + 0.2 * steig)
    while ende < min(len(env), punkt[-1] + 0.8 * steig) and env[ende] > 2.5 * ruhe:
        ende += 1
    grenzen = [anfang, *grenzen, ende]
    runde = runden // 2                                               # mittlere Runde
    anker = {}
    hell_n = hell / (float(hell.max()) or 1)
    for j in range(n):
        i = runde * n + j
        s, e = grenzen[i], grenzen[i + 1]
        if ZAHLWORTE[j].endswith("s") and i + 1 < soll:
            # Im Fluss verschmilzt der Schluss-Zischlaut („sechs“) mit dem Anlaut des nächsten
            # Wortes („sieben“): das Wort behält ihn, bis kurz vor den nächsten Vokal
            grenze = int(punkt[i + 1] - 0.02 * rate)
            zisch = np.nonzero(hell_n[e:grenze] > 0.1)[0]
            if len(zisch):
                e = min(grenze, e + int(zisch[-1]) + int(0.015 * rate))
        c = mono[s:e] * (0.9 / (float(np.max(np.abs(mono[s:e]))) or 1.0))
        fade = min(len(c), int(0.008 * rate))
        c[:fade] *= np.linspace(0, 1, fade)
        c[-fade:] *= np.linspace(1, 0, fade)
        schreibe_wav(ziel / f"{j + 1}.wav", np.stack([c, c], axis=1), rate)
        anker[str(j + 1)] = round(max(0.0, (punkt[i] - s) / rate), 4)
        print(f"{ziel / f'{j + 1}.wav'}  {ZAHLWORTE[j]:7s} {(e - s) / rate:.2f} s, Schlag bei "
              f"{anker[str(j + 1)]:.2f} s  (Aufnahme {s / rate:.2f}–{e / rate:.2f} s, "
              f"Schlag {punkt[i] / rate:.2f} s)", flush=True)
    (ziel / "zaehlstimme.json").write_text(json.dumps(
        {"tempo": round(gemessen, 1), "runde": runde + 1, "anker": anker}, indent=2) + "\n")
    print(f"gezähltes Tempo {gemessen:.1f} (Vorgabe {tempo:g}); Abweichung vom Raster im Mittel "
          f"{np.mean(np.abs(abw)):.0f} ms, höchstens {np.max(np.abs(abw)):.0f} ms")
    print(f"Rohaufnahme bleibt liegen: {roh} (neu zerlegen mit --roh; löschen, wenn alles passt)")
    return 0


def cmd_klavier(args) -> int:
    """Spielt Fassungen auf dem eigenen Klavier und nimmt sie zugleich selbst auf (ohne GarageBand)."""
    import time

    src = Path(args.datei)
    piece = parse_piece(src)
    if [e for e in check_piece(piece) if not e.endswith("(Hinweis)")]:
        raise KunoError("Notation hat Fehler; erst mit 'pruefen' beheben")
    tempo, anschlag, count_in, beats, beat_q = zeitmass(piece, args)
    serie = []
    for teil in args.serie.split(","):
        s, _, f = teil.strip().partition(":")
        f = f.strip() or "betont"
        if f not in ("betont", "allein"):
            raise KunoError(f"Fassung '{f}' unbekannt (betont oder allein)")
        serie.append((VOICE_ALIASES[s.strip().upper()], f))
    geraet, eingang = klavier_aus(args)
    if not eingang:
        raise KunoError(f"Kein Audio-Eingang eingestellt: {EINSTELLUNGEN} nennt kein 'eingang', "
                        "und --eingang fehlt.")
    midi = midi_oeffnen(geraet)
    rec = CoreAudioAufnahme(eingang)
    print(f"Klavier: {midi.name}; Aufnahme: {rec.name}; {len(serie)} Fassung(en)", flush=True)
    for v, f in serie:
        tl, dauer = klavier_folge(piece, v, f, anschlag, args.hintergrund, tempo, count_in, beats, beat_q)
        print(f"… {VOICE_NAMES[v]} {f} ({dauer:.0f} s)", flush=True)
        with rec:
            abspielen(midi, tl, 1.0)
            time.sleep(args.ausklang)
        path, ab, peak = zu_mp3(rec.audio(), rec.rate, piece, src, v, f, Path(args.ziel), args.zusatz,
                                tempo, count_in, beats, beat_q, zaehl_einstellung(piece, args),
                                args.zaehlen_laut)
        warnung = "  ACHTUNG: fast übersteuert, Gain zurückdrehen" if peak > 0.97 else ""
        print(f"{path}  (Spitze {peak:.2f}){warnung}", flush=True)
        time.sleep(args.pause)
    return 0


# ---------------------------------------------------------------- Befehle

def cmd_pruefen(args) -> int:
    piece = parse_piece(Path(args.datei))
    errs = check_piece(piece)
    takt = piece.meta.get("takt", "4/4")
    print(f"titel: {piece.meta.get('titel', '?')}  takt: {takt}  tempo: {piece.meta.get('tempo', '?')}")
    print("ablauf: " + " → ".join(piece.order))
    for sec in piece.sections.values():
        rng = []
        for v in VOICES:
            ps = [p for bar in sec.measures.get(v, []) for n in bar for p in n.pitches]
            if ps:
                rng.append(f"{v} {midi_to_name(min(ps))}–{midi_to_name(max(ps))}")
        n = max((len(m) for m in sec.measures.values()), default=0)
        print(f"  {sec.name}: {n} Takte; " + ", ".join(rng))
    events, total = build_events(piece)
    print(f"Dauer: {float(total) * 60 / float(piece.meta.get('tempo', 80)):.0f} s, {len(events)} Töne")
    hard = [e for e in errs if not e.endswith("(Hinweis)")]
    for e in errs:
        print(("FEHLER " if e in hard else "hinweis ") + e)
    print("OK" if not hard else f"{len(hard)} Fehler")
    return 1 if hard else 0


def cmd_mp3(args) -> int:
    src = Path(args.datei)
    piece = parse_piece(src)
    hard = [e for e in check_piece(piece) if not e.endswith("(Hinweis)")]
    if hard:
        for e in hard:
            print("FEHLER " + e, file=sys.stderr)
        raise KunoError("Notation hat Fehler; erst mit 'pruefen' beheben")
    tempo = float(args.tempo or piece.meta.get("tempo", 80))
    anschlag = max(1, min(127, int(args.anschlag or piece.meta.get("anschlag", 70))))
    count_in = int(args.einzaehlen if args.einzaehlen is not None else piece.meta.get("einzaehlen", 1))
    num, den = (int(x) for x in str(piece.meta.get("takt", "4/4")).split("/"))
    beat_q = Fraction(4, den)
    beats = num
    events, total = build_events(piece)
    title = piece.meta.get("titel") or src.stem
    out = Path(args.ziel) if args.fertig else Path(args.ziel) / PROBE
    out.mkdir(parents=True, exist_ok=True)
    regs =[VOICE_ALIASES[x.strip().upper()] for x in args.nur.split(",")] if args.nur else VOICES
    fassungen = ["allein", "betont"] if args.fassung == "beide" else [args.fassung]
    suffix = "" if args.klang == "klavier" else " (Chor)"
    zaehlen = zaehl_einstellung(piece, args)
    sec_per_q = 60.0 / tempo
    for v in regs:
        zeiten = zaehl_zeiten(piece, v, beats, beat_q)
        for f in fassungen:
            levels = {x: (127 if x == v else (0 if f == "allein" else args.hintergrund)) for x in VOICES}
            audio = render(events, total, tempo, args.klang, levels, count_in, beats, beat_q, anschlag)
            audio = zaehlen_mischen(audio, RATE, zeiten, sec_per_q,
                                    count_in * beats * float(beat_q) * sec_per_q, beat_q, zaehlen,
                                    args.zaehlen_laut)
            path = out / datei_name(title, v, f, suffix)
            write_mp3(audio, path)
            print(f"{path}  ({len(audio) / RATE:.0f} s, {path.stat().st_size // 1024} KB)")
    return 0


def cmd_seite(args) -> int:
    from PIL import Image
    src = Path(args.quelle)
    if src.suffix.lower() != ".pdf":
        img = Image.open(src)
    else:
        data = src.read_bytes()
        m = re.search(rb"/Filter\s*/DCTDecode.*?stream\r?\n", data, re.S)
        if not m:
            raise KunoError("Im PDF ist kein JPEG-Bild; bitte als Bild (PNG/JPEG) scannen")
        start = m.end()
        end = data.find(b"\xff\xd9", start)
        import io
        img = Image.open(io.BytesIO(data[start:end + 2]))
        rot = re.findall(rb"/Rotate\s+(-?\d+)", data)
        angle = max((int(r) for r in rot), key=abs, default=0) % 360
        if angle:
            img = img.rotate(-angle, expand=True)
    img = img.convert("L")
    if not args.teilen:
        img.save(args.ziel)
        print(f"{args.ziel}  {img.size[0]}x{img.size[1]}")
        return 0
    # Doppelseite: an der hellsten senkrechten Spalte nahe der Mitte teilen
    import numpy as np
    arr = np.asarray(img).astype(float)
    w = arr.shape[1]
    lo, hi = int(w * 0.4), int(w * 0.6)
    cut = lo + int(np.argmax(arr[:, lo:hi].mean(axis=0)))
    ziel = Path(args.ziel)
    for tag, box in (("L", (0, 0, cut, img.size[1])), ("R", (cut, 0, img.size[0], img.size[1]))):
        p = ziel.with_name(f"{ziel.stem}-{tag}{ziel.suffix}")
        img.crop(box).save(p)
        print(f"{p}  {box[2] - box[0]}x{img.size[1]}")
    return 0


def cmd_zoom(args) -> int:
    from PIL import Image
    img = Image.open(args.bild)
    w, h = img.size
    box = (int(args.x0 * w), int(args.y0 * h), int(args.x1 * w), int(args.y1 * h))
    part = img.crop(box)
    scale = max(1.0, 1800 / part.size[0])
    part = part.resize((int(part.size[0] * scale), int(part.size[1] * scale)), Image.LANCZOS)
    part.save(args.ziel)
    print(f"{args.ziel}  {part.size[0]}x{part.size[1]}")
    return 0


TREBLE_BOTTOM = 7 * 4 + 2   # E4 als Stufenzahl (7 * Oktave + Stufe C=0..H=6)
BASS_BOTTOM = 7 * 2 + 4     # G2
STEP_NAMES = "CDEFGAB"


def find_staves(dark, strip: int):
    """Notenlinien je senkrechtem Streifen: Liste von (x_mitte, [unterste Linie y, Abstand]) je System."""
    import numpy as np
    h, w = dark.shape
    result = []
    for x0 in range(0, w - strip // 2, strip):
        prof = dark[:, x0:x0 + strip].mean(axis=1)
        rows = np.where(prof > 0.55)[0]
        lines: list[float] = []
        if len(rows):
            grp = [rows[0]]
            for r in rows[1:]:
                if r - grp[-1] <= 2:
                    grp.append(r)
                else:
                    if len(grp) <= 5:          # Balken sind dicker als Notenlinien
                        lines.append(sum(grp) / len(grp))
                    grp = [r]
            if len(grp) <= 5:
                lines.append(sum(grp) / len(grp))
        staves = []
        i = 0
        while i + 4 < len(lines):
            gaps = [lines[i + k + 1] - lines[i + k] for k in range(4)]
            d = sum(gaps) / 4
            if d > 4 and max(gaps) - min(gaps) <= max(2.5, d * 0.25):
                staves.append((lines[i + 4], d))
                i += 5
            else:
                i += 1
        result.append((x0 + strip / 2, staves))
    return result


def cmd_raster(args) -> int:
    """Ausschnitt mit eingezeichneten Tonhöhen (Linien und Zwischenräume beschriftet)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    img = Image.open(args.bild).convert("L")
    w, h = img.size
    box = (int(args.x0 * w), int(args.y0 * h), int(args.x1 * w), int(args.y1 * h))
    part = img.crop(box)
    arr = np.asarray(part)
    dark = arr < 150
    strips = find_staves(dark, args.streifen)
    nst = max((len(s) for _, s in strips), default=0)
    if nst == 0:
        raise KunoError("keine Notenlinien gefunden; Ausschnitt größer wählen")
    # nur Streifen mit der häufigsten Zahl an Systemen verwenden, dazwischen interpolieren
    counts = [len(s) for _, s in strips]
    best = max(set(counts), key=counts.count)
    good = [(x, s) for x, s in strips if len(s) == best]
    clefs = (args.schluessel * best)[:best]
    scale = max(1.0, args.breite / part.size[0])
    big = part.resize((int(part.size[0] * scale), int(part.size[1] * scale)), Image.LANCZOS).convert("RGB")
    draw = ImageDraw.Draw(big, "RGBA")
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", int(14 * max(1, scale / 2)))
    except OSError:
        font = ImageFont.load_default()
    xs_all = np.array([x for x, _ in good], dtype=float)
    fits = []
    for si in range(best):
        ys = np.array([s[si][0] for _, s in good]); ds = np.array([s[si][1] for _, s in good])
        d = float(np.median(ds))
        keep = np.ones(len(ys), bool)
        for _ in range(3):                      # Gerade durch die unterste Linie, Ausreißer weg
            b, a = np.polyfit(xs_all[keep], ys[keep], 1) if keep.sum() >= 2 else (0.0, float(np.median(ys)))
            keep = np.abs(ys - (a + b * xs_all)) < d * 0.4
        fits.append((a, b, d))
    for si in range(best):
        base = TREBLE_BOTTOM if clefs[si] == "v" else BASS_BOTTOM
        a, b, d = fits[si]
        for step in range(-5, 14):
            pts = []
            for x in (0, part.size[0]):
                pts.append((x * scale, (a + b * x - step * d / 2) * scale))
            on_line = step % 2 == 0
            col = (0, 140, 255, 150) if on_line else (255, 0, 120, 90)
            if 0 <= step <= 8 or on_line:
                draw.line(pts, fill=col, width=1)
            n = base + step
            label = f"{STEP_NAMES[n % 7]}{n // 7}"
            for lx in range(0, part.size[0], args.beschriftung):
                y = a + b * lx - step * d / 2
                draw.text((lx * scale + 2, y * scale - 8 * max(1, scale / 2)), label,
                          fill=(0, 90, 200, 255) if on_line else (200, 0, 100, 255), font=font)
    big.save(args.ziel)
    print(f"{args.ziel}  {big.size[0]}x{big.size[1]}  Systeme: {best} ({clefs}), Streifen: {len(good)}/{len(strips)}")
    return 0


DUR_TOKENS = [(Fraction(6), "1."), (Fraction(4), "1"), (Fraction(3), "2."), (Fraction(2), "2"),
              (Fraction(3, 2), "4."), (Fraction(1), "4"), (Fraction(3, 4), "8."), (Fraction(1, 2), "8"),
              (Fraction(1, 4), "16")]


def dur_split(q: Fraction) -> list[str]:
    out = []
    while q > 0:
        for v, t in DUR_TOKENS:
            if v <= q:
                out.append(t); q -= v; break
        else:
            out.append(f"?{q}"); break
    return out


def read_musicxml(path: Path):
    """Takte einer MusicXML-Datei (auch .mxl) als Liste je System (Staff 1/2) von Notenköpfen."""
    import io, zipfile
    import xml.etree.ElementTree as ET
    data = path.read_bytes()
    if data[:2] == b"PK":
        z = zipfile.ZipFile(io.BytesIO(data))
        name = next(n for n in z.namelist() if n.endswith(".xml") and not n.startswith("META-INF"))
        data = z.read(name)
    root = ET.fromstring(data)
    measures = []   # je Takt: (laenge, [kopf dicts])
    parts = root.findall("part")
    # Audiveris: ein Part mit zwei Staffs, oder zwei Parts mit je einem Staff
    per_part = []
    for pi, part in enumerate(parts):
        div = 1; beats = (4, 4); rows = []
        for m in part.findall("measure"):
            heads = []; t = Fraction(0); last_start = Fraction(0); maxt = Fraction(0)
            for el in m:
                if el.tag == "attributes":
                    if el.find("divisions") is not None:
                        div = int(el.find("divisions").text)
                    ts = el.find("time")
                    if ts is not None and ts.find("beats") is not None:
                        beats = (int(ts.find("beats").text), int(ts.find("beat-type").text))
                elif el.tag == "backup":
                    t -= Fraction(int(el.find("duration").text), div)
                elif el.tag == "forward":
                    t += Fraction(int(el.find("duration").text), div)
                elif el.tag == "note":
                    if el.find("grace") is not None:
                        continue
                    d = Fraction(int(el.find("duration").text), div) if el.find("duration") is not None else Fraction(0)
                    start = last_start if el.find("chord") is not None else t
                    staff = int(el.findtext("staff", "1")) + (1 if pi > 0 and len(parts) > 1 else 0)
                    h = {"start": start, "dur": d, "staff": staff, "stem": el.findtext("stem", ""),
                         "voice": el.findtext("voice", "1"), "rest": el.find("rest") is not None,
                         "tie": any(x.get("type") == "start" for x in el.findall("tie")), "midi": None}
                    if not h["rest"]:
                        pe = el.find("pitch")
                        step = pe.findtext("step"); octv = int(pe.findtext("octave"))
                        alter = int(float(pe.findtext("alter", "0")))
                        h["midi"] = 12 * (octv + 1) + STEPS[step] + alter
                    heads.append(h)
                    if el.find("chord") is None:
                        last_start = t; t += d
                    maxt = max(maxt, t)
            want = Fraction(beats[0] * 4, beats[1])
            rows.append((want, maxt, heads))
        per_part.append(rows)
    n = max(len(r) for r in per_part)
    for i in range(n):
        want = max(r[i][0] for r in per_part if i < len(r))
        maxt = max(r[i][1] for r in per_part if i < len(r))
        heads = [h for r in per_part if i < len(r) for h in r[i][2]]
        measures.append((want, maxt, heads))
    return measures


def roles_of_measure(heads):
    """Ordnet Notenköpfe den Stimmen S A T B zu (Staff 1: Hals hoch S, runter A; Staff 2: T, B)."""
    out = {v: [] for v in VOICES}
    for staff, (up, down) in ((1, ("S", "A")), (2, ("T", "B"))):
        hs = [h for h in heads if h["staff"] == staff]
        vstem = {}
        for h in hs:
            if h["stem"] in ("up", "down"):
                vstem.setdefault(h["voice"], []).append(h["stem"])
        vrole = {v: (up if st.count("up") >= st.count("down") else down) for v, st in vstem.items()}
        by_start = {}
        for h in hs:
            if not h["rest"]:
                by_start.setdefault((h["start"], h["stem"], h["voice"]), []).append(h)
        for (start, stem, voice), grp in by_start.items():
            grp.sort(key=lambda h: -h["midi"])
            if stem == "up":
                out[up].append(grp[0]); out[up] += grp[1:] if len(grp) > 1 and any(
                    x["stem"] == "down" and x["start"] == start for x in hs) else []
                if len(grp) > 1 and not any(x["stem"] == "down" and x["start"] == start for x in hs):
                    out[down] += grp[1:]
            elif stem == "down":
                out[down].append(grp[-1])
                if len(grp) > 1:
                    if any(x["stem"] == "up" and x["start"] == start for x in hs):
                        out[down] += grp[:-1]
                    else:
                        out[up] += grp[:-1]
            else:   # ohne Hals (ganze Noten): oben/unten
                out[up].append(grp[0]); out[down].append(grp[-1])
                if len(grp) == 1 and vrole.get(voice) == up:
                    pass
        for h in hs:
            if h["rest"]:
                out[vrole.get(h["voice"], up)].append(h)
    return out


def voice_tokens(hs, partner, length: Fraction) -> tuple[str, list[str]]:
    """Tokens eines Taktes für eine Stimme; Lücken aus der Partnerstimme (unisono) oder Pausen."""
    notes = {}
    for h in hs:
        notes.setdefault(h["start"], []).append(h)
    pnotes = {}
    for h in partner:
        if not h["rest"]:
            pnotes.setdefault(h["start"], []).append(h)
    toks, notes_used = [], []
    t = Fraction(0)
    flags = []
    while t < length:
        grp = [h for h in notes.get(t, []) if not h["rest"]] or None
        rest = [h for h in notes.get(t, []) if h["rest"]]
        src = "n"
        if grp is None and rest:
            d = rest[0]["dur"] or (length - t)
            toks += [f"r/{x}" for x in dur_split(min(d, length - t))]; t += min(d, length - t); continue
        if grp is None and t in pnotes:
            grp = pnotes[t]; src = "p"
        if grp is None:
            nxt = min([s for s in list(notes) + list(pnotes) if s > t], default=length)
            toks += [f"r/{x}" for x in dur_split(nxt - t)]; flags.append("Lücke"); t = nxt; continue
        d = min(h["dur"] for h in grp) or Fraction(1)
        d = min(d, length - t)
        name = "+".join(sorted({midi_to_name(h["midi"]) for h in grp}, key=pitch_to_midi))
        parts = dur_split(d)
        tie = any(h["tie"] for h in grp)
        for i, x in enumerate(parts):
            toks.append(f"{name}/{x}" + ("~" if i < len(parts) - 1 or tie else ""))
        if src == "p":
            flags.append("unisono?")
        t += d
    return " ".join(toks), flags


def cmd_entwurf(args) -> int:
    nr = 0
    for f in args.dateien:
        measures = read_musicxml(Path(f))
        print(f"% Entwurf aus {Path(f).name}: {len(measures)} Takte — Takt für Takt gegen den Scan prüfen!")
        rows = {v: [] for v in VOICES}
        notes = []
        for want, maxt, heads in measures:
            nr += 1
            length = want if maxt <= want or not args.frei else maxt
            roles = roles_of_measure(heads)
            partner = {"S": "A", "A": "S", "T": "B", "B": "T"}
            for v in VOICES:
                tok, flags = voice_tokens(roles[v], roles[partner[v]], length)
                rows[v].append(tok)
                if flags:
                    notes.append(f"Takt {nr} {v}: {', '.join(sorted(set(flags)))}")
            if maxt != want:
                notes.append(f"Takt {nr}: erkannte Länge {maxt} statt {want} Viertel")
        for i in range(0, len(rows["S"]), 4):
            print(f"% Takte {nr - len(rows['S']) + i + 1}–{nr - len(rows['S']) + min(i + 4, len(rows['S']))}")
            for v in VOICES:
                print(f"{v}: " + " | ".join(rows[v][i:i + 4]) + " |")
        for n in notes:
            print(f"% prüfen: {n}")
    return 0


def zaehl_optionen(p) -> None:
    p.add_argument("--zaehlen", help="Zählstimme in Pausen ab halbem Takt (macOS-Stimme, z. B. Anna, "
                                     "Reed; 'aus' = keine; Standard aus Frontmatter 'zaehlen:')")
    p.add_argument("--zaehlen-laut", dest="zaehlen_laut", type=float, default=ZAEHLEN_LAUT,
                   help=f"Spitze der Zählstimme 0..1 (Musik 0.89; Standard {ZAEHLEN_LAUT})")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="kuno.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pruefen"); p.add_argument("datei"); p.set_defaults(fn=cmd_pruefen)
    p = sub.add_parser("mp3"); p.add_argument("datei"); p.add_argument("--ziel", required=True)
    p.add_argument("--klang", choices=list(PROGRAMS), default="klavier")
    p.add_argument("--tempo", type=float); p.add_argument("--einzaehlen", type=int)
    p.add_argument("--hintergrund", type=int, default=64,
                   help="Lautstärke der mitklingenden Stimmen (MIDI 0..127, Standard 64)")
    p.add_argument("--anschlag", type=int,
                   help="Anschlagstärke 1..127 (weicher = kleiner; Standard aus Frontmatter, sonst 70)")
    p.add_argument("--nur"); p.add_argument("--fassung", choices=["allein", "betont", "beide"],
                                            default="beide")
    p.add_argument("--fertig", action="store_true",
                   help=f"direkt in <ziel> statt in <ziel>/{PROBE}/ (nur ohne Klavieraufnahme)")
    zaehl_optionen(p)
    p.set_defaults(fn=cmd_mp3)
    p = sub.add_parser("geraete"); p.set_defaults(fn=cmd_geraete)
    p = sub.add_parser("eingaenge"); p.set_defaults(fn=cmd_eingaenge)
    p = sub.add_parser("stimme"); p.add_argument("ziel")
    p.add_argument("--eingang", default="Mikrofon", help="Teil des Namens des Audio-Eingangs")
    p.add_argument("--zahlen", type=int, default=8, help="bis zu welcher Zahl (Standard 8)")
    p.add_argument("--tempo", type=float, default=150, help="Tempo der Zählroutine (Standard 150)")
    p.add_argument("--runden", type=int, default=3, help="wie oft hintereinander gezählt wird (Standard 3)")
    p.add_argument("--roh", help="vorhandene Rohaufnahme (WAV) neu zerlegen statt aufnehmen")
    p.set_defaults(fn=cmd_stimme)
    p = sub.add_parser("klavier"); p.add_argument("datei"); p.add_argument("--ziel", required=True)
    p.add_argument("--serie", required=True, help='z. B. "A:betont,A:allein,T:betont"')
    p.add_argument("--geraet", help="Teil des Namens des MIDI-Ausgangs (Standard: 'klavier' der Einstellungen)")
    p.add_argument("--eingang", help="Teil des Namens des Audio-Eingangs (Standard: 'eingang' der Einstellungen)")
    p.add_argument("--zusatz", default="", help="Anhang am Dateinamen (Standard: keiner)")
    p.add_argument("--anschlag", type=int)
    p.add_argument("--hintergrund", type=int, default=64)
    p.add_argument("--pause", type=float, default=3); p.add_argument("--ausklang", type=float, default=3)
    p.add_argument("--tempo", type=float); p.add_argument("--einzaehlen", type=int)
    zaehl_optionen(p)
    p.set_defaults(fn=cmd_klavier)
    for name, fn in (("spielen", cmd_spielen), ("aufnahme", cmd_aufnahme)):
        p = sub.add_parser(name); p.add_argument("datei")
        if name == "aufnahme":
            p.add_argument("wav"); p.add_argument("--ziel", required=True)
            p.add_argument("--zusatz", default="", help="Anhang am Dateinamen (Standard: keiner)")
            zaehl_optionen(p)
        else:
            p.add_argument("--geraet", help="Teil des Namens des MIDI-Ausgangs (Standard: 'klavier' der Einstellungen)")
            p.add_argument("--warten", type=float, default=5, help="Sekunden bis zum Start")
            p.add_argument("--anschlag", type=int)
            p.add_argument("--hintergrund", type=int, default=64,
                           help="Anschlag der übrigen Stimmen relativ (0..127, Standard 64 = halb)")
        p.add_argument("--stimme", required=True)
        p.add_argument("--fassung", choices=["allein", "betont"], default="betont")
        p.add_argument("--tempo", type=float); p.add_argument("--einzaehlen", type=int)
        if name == "aufnahme":
            p.set_defaults(anschlag=None)
        p.set_defaults(fn=fn)
    p = sub.add_parser("seite"); p.add_argument("quelle"); p.add_argument("ziel")
    p.add_argument("--teilen", action="store_true", help="Doppelseite in <ziel>-L und <ziel>-R teilen")
    p.set_defaults(fn=cmd_seite)
    p = sub.add_parser("zoom"); p.add_argument("bild")
    for k in ("x0", "y0", "x1", "y1"):
        p.add_argument(k, type=float)
    p.add_argument("ziel"); p.set_defaults(fn=cmd_zoom)
    p = sub.add_parser("raster"); p.add_argument("bild")
    for k in ("x0", "y0", "x1", "y1"):
        p.add_argument(k, type=float)
    p.add_argument("ziel")
    p.add_argument("--schluessel", default="vb", help="Schlüssel der Systeme von oben: v=Violin, b=Bass")
    p.add_argument("--breite", type=int, default=2000)
    p.add_argument("--streifen", type=int, default=60)
    p.add_argument("--beschriftung", type=int, default=150, help="Abstand der Beschriftungen (px)")
    p.set_defaults(fn=cmd_raster)
    p = sub.add_parser("entwurf"); p.add_argument("dateien", nargs="+")
    p.add_argument("--frei", action="store_true", help="Taktlänge wie erkannt statt wie Taktart")
    p.set_defaults(fn=cmd_entwurf)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except KunoError as e:
        print(f"*** kuno: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
