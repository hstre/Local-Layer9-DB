# Kleinflaschen-Literatur: offene Vorschläge

Diese Ablage ist der gemeinsame Einstieg für die Gegenprüfung. Die Pakete sind **unbegutachtet** und **nicht ins Journal übernommen**. Ein hier abgelegter Vorschlag ändert weder den Arbeitsvorrat der Engine noch einen Claim-Status und startet keine Jury.

| Paket | Stand | Originalstellen für den ersten Prüfdurchgang |
| --- | --- | --- |
| 18.12.2026 · Pilot: drei Arbeiten | [Bericht](2026-12-18-pilot/bericht.md) · [Importvorschlag](2026-12-18-pilot/proposal.json) | [Orii–Tsuji §4.1](https://arxiv.org/pdf/2601.09067v1), [Gomi–Thiang §6.2.2](https://arxiv.org/pdf/1806.11385v2#page=31), [Doyle–Rossetti](https://arxiv.org/pdf/math/0407422v3) |
| 18.12.2026 · Hodge-Spektrum und C-6 | [Bericht](2026-12-18-nachtrag/bericht.md) · [Importvorschlag](2026-12-18-nachtrag/proposal.json) | [Gordon–Rossetti, Satz 1.3 und Bem. 2.7(i)](https://doi.org/10.5802/aif.2007), [Baraglia §9.1](https://arxiv.org/pdf/1105.0290v3#page=57) |

**Für die Gegenprüfung:** Erst die Originalstellen prüfen und das eigene Urteil festhalten, dann Bericht und JSON abgleichen. Wer Bericht oder Ableitung schon gesehen hat, vermerkt das. Die Importvorschläge nur einzeln und nur auf einer Kopie testen: `PYTHONPATH=src python tools/apply_proposal.py data <proposal.json>`, **ohne** `--write`. Beide Pakete verwenden lokale symbolische Referenzen und sind keine gemeinsame Transaktion. Vor einer später gesondert freigegebenen Übernahme den aktuellen Journal-Kopf, Dubletten und die tatsächliche Identität des Operators prüfen. Die Angaben zum Lese- und Prüfumfang sind Selbstauskunft nach ADR-0012.
