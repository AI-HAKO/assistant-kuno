# assistant-kuno

Assistent **Kuno** für AIbex AIBOS: ein warmherziger Chorleiter, der aus eingescannten Chornoten die Stimmen Sopran, Alt, Tenor und Bass herausschreibt und daraus Übe-MP3s je Register macht, die Stimme allein und hervorgehoben mit leisen übrigen Stimmen.

## Voraussetzungen

- AIBOS ≥ 0.7.1, Vault mit AIBOS gebunden
- **macOS** (Aufnahme, MIDI und Vorspielen nutzen macOS)
- Die Abhängigkeiten holt AIBOS mit: `worker-kuno` (Python mit music21, tinysoundfont, lameenc, numpy), `worker-audiveris` (Notenerkennung Audiveris, AGPL 3.0), `skill-memo`, `skill-improve`

## Holen und zuordnen

```bash
aibos --fetch assistant-kuno
```

Danach im Projekt `/aibos-assistant Kuno`.

## Benutzen

Scan (PDF oder Foto) nach `@Noten/` legen und im Chat sagen: „Mach Übe-MP3s aus *Stück*“. Kuno klärt Ablauf und Tempo, prüft jeden Takt gegen den Scan, spielt die Stimmen zum Vorhören vor und schreibt die MP3s nach `@Audio/<Stück>/`.

- **Klang:** Standard ist ein SoundFont-Klavier. Wer ein Digitalpiano mit MIDI über USB und ein Audio-Interface hat, sagt „Ich habe ein eigenes Klavier“; Kuno richtet es ein und nimmt dann darauf auf.
- **Zählstimme:** In Pausen zählt auf Wunsch eine Stimme leise mit. Das Paket bringt eine erprobte Zählstimme mit; Kuno bietet beim ersten Stück an, sie zu übernehmen oder eine eigene aufzunehmen.
- Einstellungen und Zählstimme liegen in `@Data/assistant-kuno/` des Projekts.

Noten sind meist urheberrechtlich geschützt; die Übe-MP3s sind für den eigenen Chor gedacht.

## Lizenz

Apache-2.0, siehe `LICENSE` und `NOTICE`.
