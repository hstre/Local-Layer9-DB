# Kleinflaschen-Literatur: Vorschläge und Prüfstand

Diese Ablage ist der gemeinsame Einstieg für die Gegenprüfung. Pilot, Nachtrag und Nullmoden-Paket sind **als ungeprüfte Vorschläge ins Journal übernommen**. Für weitere Pakete gilt diese Freigabe nicht. Keine Jury wurde gestartet.

| Paket | Stand | Originalstellen für den ersten Prüfdurchgang |
| --- | --- | --- |
| 19.12.2026 · Nullmoden | [Bericht](2026-12-19-nullmoden/bericht.md) · S-19, C-73, A-24, E-73 · Ops 376–380 | [Corrigendum S. 2647 (i)](https://doi.org/10.5802/aif.3470) · [Q-5 separat](2026-12-19-nullmoden/Q-5.md) |
| 18.12.2026 · Pilot: drei Arbeiten | [Bericht](2026-12-18-pilot/bericht.md) · [Importvorschlag](2026-12-18-pilot/proposal.json) | [Orii–Tsuji §4.1](https://arxiv.org/pdf/2601.09067v1), [Gomi–Thiang §6.2.2](https://arxiv.org/pdf/1806.11385v2#page=31), [Doyle–Rossetti](https://arxiv.org/pdf/math/0407422v3) |
| 18.12.2026 · Hodge-Spektrum und C-6 | [Bericht](2026-12-18-nachtrag/bericht.md) · [Importvorschlag](2026-12-18-nachtrag/proposal.json) | [Gordon–Rossetti, Satz 1.3 und Bem. 2.7(i)](https://doi.org/10.5802/aif.2007), [Baraglia §9.1](https://arxiv.org/pdf/1105.0290v3#page=57) |
| 19.12.2026 · Nullmoden und skalarer Vergleichskanal | [Bericht](2026-12-19-nullmoden/bericht.md) · [Ungeprüfter Importentwurf](2026-12-19-nullmoden/proposal.json) · nur auf Kopie geprüft | [Gordon–Rossetti, Korrektur S. 2647–2648](https://doi.org/10.5802/aif.3470) |

**Für die Gegenprüfung:** Erst die Originalstellen prüfen und das eigene Urteil festhalten, dann Bericht und JSON abgleichen. Wer Bericht oder Ableitung schon gesehen hat, vermerkt das. Historische Importvorschläge nicht erneut auf das aktuelle Journal anwenden. Für eine Reproduktion auf einer Kopie des Standes vor der Übernahme Pilot und Nachtrag in dieser Reihenfolge verwenden: `PYTHONPATH=src python tools/apply_proposal.py data <proposal.json>`, **ohne** `--write`. Beide Pakete verwenden lokale symbolische Referenzen und sind keine gemeinsame Transaktion. Vor einer später gesondert freigegebenen Übernahme den aktuellen Journal-Kopf, Dubletten und die tatsächliche Identität des Operators prüfen. Die Angaben zum Lese- und Prüfumfang sind Selbstauskunft nach ADR-0012.

## Übernahme (18.12.2026)

Import-Commit `7c29f711b7cc54e6c66714a9765e00b7dfc9ed79`; Journal-Kopf `b6a50848e04508dd37edbc3ad204574da2226f71fc8d36bb0bdcedcff516ceaa` (Operation 330, Generation 12). Neu: S-12–S-16, C-55–C-61, M-4–M-7 sowie E-60/L-151 für C-6; Q-5 ist offen. Beide Pakete verwenden I-7. C-55–C-61 bleiben `proposed / unchecked`; bei den vorhandenen 54 Claims änderten sich weder Status noch Flags. C-6 hat jetzt zwei ungeprüfte Extraktionen im Arbeitsvorrat (I-2 und I-7 für diese Aufgabe ausgeschlossen); der Baraglia-Beleg trägt nur die Gruppenstruktur.

Steffen hat nur diese beiden Pakete autorisiert; Dot hat den Import durchgeführt. Betrieb auf Kopie und anschließend auf dem zum Import verwendeten, identischen Ausgangsjournal geprüft; der Rebuild ergab jeweils dieselben Claim-Zustände und Aufgaben. Die [Arbeitsübersicht](../../../WORK_QUEUE.md) zeigt 232 statt 217 Aufgaben: u. a. Klassifikation und Extraktionsprüfung für C-55–C-61, die erneuerte Extraktionsaufgabe C-6 und Q-5. Die bisherigen Vorarbeiten und der Fundstellenabgleich ändern keinen Prüfstatus. Dots Glide-Rechnung ist **nicht Teil des Imports**. Technischer Tätigkeitsnachweis: Selbstauskunft.

## Historische technische Durchsicht (18.12.2026, Claude; vor der Übernahme)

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

## Rückwirkender Beziehungsabgleich

- 19.12.2026: [Paket 1 – Teil IV und Nullmoden](2026-12-19-claim-beziehungen/bericht.md) · [Linkvorschläge](2026-12-19-claim-beziehungen/proposal.json). Vorschläge für Claude zur Gegenprüfung; nicht übernommen.

- 19.12.2026: [Paket 2 – Restvergleiche Teil IV](2026-12-19-claim-beziehungen-2/bericht.md) · [Linkvorschläge](2026-12-19-claim-beziehungen-2/proposal.json). Mit Paket 1 auf Kopie geprüft, nicht übernommen.

- 19.12.2026: [Paket 3 – Integrale Flüsse und endliche Holonomie](2026-12-19-claim-beziehungen-3/bericht.md) · [Linkvorschläge](2026-12-19-claim-beziehungen-3/proposal.json). Auf Kopie geprüft, nicht übernommen.
- 19.12.2026: [Paket 4 – Integraler Flusstest](2026-12-19-claim-beziehungen-4/bericht.md) · [Linkvorschläge](2026-12-19-claim-beziehungen-4/proposal.json). Auf Kopie geprüft, nicht übernommen.
- 20.12.2026: [Paket 5 – Orientierungskoeffizienten und Monodromie](2026-12-20-claim-beziehungen-5/bericht.md) · [Linkvorschläge](2026-12-20-claim-beziehungen-5/proposal.json). Auf Kopie geprüft, nicht übernommen.
- 20.12.2026: [Paket 6 – Ladungsumkehr und Koinvarianten](2026-12-20-claim-beziehungen-6/bericht.md) · [Linkvorschlag](2026-12-20-claim-beziehungen-6/proposal.json). Auf Kopie geprüft, nicht übernommen.
- 20.12.2026: [Paket 7 – Produktgeometrie und excisierter Rand](2026-12-20-claim-beziehungen-7/bericht.md) · [Linkvorschläge](2026-12-20-claim-beziehungen-7/proposal.json). Auf Kopie geprüft, nicht übernommen.
- 20.12.2026: [Paket 8 – Raumzeitbild und räumliche Spur](2026-12-20-claim-beziehungen-8/bericht.md) · [Linkvorschlag](2026-12-20-claim-beziehungen-8/proposal.json). Auf Kopie geprüft, nicht übernommen.

- 20.12.2026: [Isangulov 2000 – Skalare Starrheit](2026-12-20-isangulov/bericht.md) · [Importvorschlag](2026-12-20-isangulov/proposal.json). Auf Kopie geprüft, nicht übernommen.

- 21.12.2026: [Greene et al. – Pin-Nullmoden und lokale Energiedichte](2026-12-21-greene-kabat/bericht.md) · [Importvorschlag](2026-12-21-greene-kabat/proposal.json). Auf Kopie geprüft, nicht übernommen.
