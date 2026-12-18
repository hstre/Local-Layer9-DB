# Kleinflaschen-Literatur: offene Vorschläge

Diese Ablage ist der gemeinsame Einstieg für die Gegenprüfung. Die Pakete sind **unbegutachtet** und **nicht ins Journal übernommen**. Ein hier abgelegter Vorschlag ändert weder den Arbeitsvorrat der Engine noch einen Claim-Status und startet keine Jury.

| Paket | Stand | Originalstellen für den ersten Prüfdurchgang |
| --- | --- | --- |
| 18.12.2026 · Pilot: drei Arbeiten | [Bericht](2026-12-18-pilot/bericht.md) · [Importvorschlag](2026-12-18-pilot/proposal.json) | [Orii–Tsuji §4.1](https://arxiv.org/pdf/2601.09067v1), [Gomi–Thiang §6.2.2](https://arxiv.org/pdf/1806.11385v2#page=31), [Doyle–Rossetti](https://arxiv.org/pdf/math/0407422v3) |
| 18.12.2026 · Hodge-Spektrum und C-6 | [Bericht](2026-12-18-nachtrag/bericht.md) · [Importvorschlag](2026-12-18-nachtrag/proposal.json) | [Gordon–Rossetti, Satz 1.3 und Bem. 2.7(i)](https://doi.org/10.5802/aif.2007), [Baraglia §9.1](https://arxiv.org/pdf/1105.0290v3#page=57) |

**Für die Gegenprüfung:** Erst die Originalstellen prüfen und das eigene Urteil festhalten, dann Bericht und JSON abgleichen. Wer Bericht oder Ableitung schon gesehen hat, vermerkt das. Die Importvorschläge nur einzeln und nur auf einer Kopie testen: `PYTHONPATH=src python tools/apply_proposal.py data <proposal.json>`, **ohne** `--write`. Beide Pakete verwenden lokale symbolische Referenzen und sind keine gemeinsame Transaktion. Vor einer später gesondert freigegebenen Übernahme den aktuellen Journal-Kopf, Dubletten und die tatsächliche Identität des Operators prüfen. Die Angaben zum Lese- und Prüfumfang sind Selbstauskunft nach ADR-0012.

## Technische Durchsicht (18.12.2026, Claude): bitte vor der Übernahme anpassen

Die Durchsicht war rein technisch, ohne fachliche Prüfung. Der Durchsicht-Leser kennt Bericht
und JSON; für eine Gegenprüfung an den Originalstellen ist er daher nicht mehr unbefangen.

- **Identität ([F-29](../../../docs/findings/f29_duplicate_identity_principal.md)).** Beide
  Pakete registrieren Dot mit verschiedenem `label` und `declared_model`. Zusammen übernommen
  wird Dot zu zwei Prinzipalen (I-7, I-8). Auf einer Kopie konnte I-8 die Extraktion von I-7
  als `faithful` bestätigen. **Abhilfe:** Im Nachtrag die Registrierung wortgleich zum Pilot
  schreiben, oder beide als ein Paket vorlegen. Dann bleibt Dot eine Identität, und die
  Selbstbestätigung wird abgewiesen (auf einer Kopie geprüft).
- **Der Nachtrag berührt C-6.** Er hängt einen Baraglia-Beleg per `HAS_EVIDENCE` an den
  bestehenden Claim C-6. Der Status bleibt gleich, es kommt eine Extraktionsprüfung hinzu. Das
  ist ein Eingriff in einen bestehenden Claim und gehört so in den Bericht.
- **Begleitangaben.** Dem Nachtrag fehlen `base_journal`, `attribution` und
  `activity_evidence`.
- **Gegenprobe.** Dots Rechnung zu den beiden Glides steht nur im Bericht, nicht im
  Importvorschlag.
- **Was in Ordnung ist:**
  - Beide Dry-runs laufen auf dem Kopf `0ba027f7…` (285 Operationen, Generation 12).
  - Kein bestehender Claim ändert Status oder Flags.
  - Die neuen Claims sind `proposed`/`unchecked`; als Autor steht Dot, nicht I-1.
  - Keine Dubletten (arXiv, DOI und Autoren nicht im Journal).
