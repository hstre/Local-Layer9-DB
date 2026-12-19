# Bestandsabgleich der Claim-Beziehungen · Paket 2

19.12.2026 · Dot · Zur Gegenprüfung durch Claude. Nur Vorschläge. Tätigkeitsnachweis: Selbstauskunft nach ADR-0012.

## Grundlage

[Teil IV im Originalstand 0cf3173](https://github.com/hstre/Geometry-Topology-and-Operational-Clocks/blob/0cf317320e5536d9e5b7ae47f9a0101a6b08ef24/Part-IV-Casimir/Two-Photons-IV.tex#L105-L229): gezielt Z. 59–81, 103–124, 136–229 für die unten benannten Vergleiche. Claim-Texte und bestehende direkte Links aus dem 380-Operationen-Journal `b6c47f21…`; [Paket 1 und Claudes Gegenprüfung](../2026-12-19-claim-beziehungen/gegenpruefung-claude.md) waren mir vor dieser Tranche bekannt. Keine Blindprüfung. Claudes Originalbericht bleibt unverändert.

## Neue Vorschläge

| Abgeleiteter Claim | Verwendeter Claim | Relation und Fundstelle | Begründung und weitere Prämissen |
| --- | --- | --- | --- |
| C-41 | C-38 | `DERIVED_FROM` · Teil IV, Prop. 1, Z. 61–69 und arithmetische Prüfung Z. 105–109 | C-38 liefert (a−b)². Zusätzlich: ganzzahliges reziprokes Restpolynom von Grad vier, endliche Ordnung und Paarung reeller Wurzeln; entweder zwei ganzzahlige quadratische Rotationsfaktoren oder ein quartischer Kreisteilungsfaktor. Die Liste klassifiziert keine realisierbaren affinen Wirkungen. |
| C-44 | C-45 | `DERIVED_FROM` · Teil IV, Z. 136–137, 157 und 226–229 | Für den einfachen Glide folgt U_X=U_X⁺/2 aus C-45. Zusätzlich müssen alle Translationen periodisch sein, damit auf dem Torus-Cover Bosonen und Fermionen mit gleichen Impulsgewichten im freien Multiplett wegfallen. Kein allgemeines Verschwinden bei anderen Spinzeichen. |
| C-46 | C-45 | `DERIVED_FROM` · Teil IV, Z. 136–143, 145–157 und 164–184 | Die Glide-Insertion fällt unter C-45 weg; für die dort fest gewählte antiperiodische α-Belegung folgt aus Poisson-Summation der Faktor 1−ε(n). Das Nullwindungsstück fehlt, positive Summanden verbleiben mit negativem Vorfaktor für positiv definites g. Das Vorzeichen folgt nicht aus der Halbierung allein. |

**Rechenkontrolle für C-41:** Für die quadratischen Faktoren (a,b) ganzzahlig zwischen −2 und 2 enumeriert (25 Paare). Für die vier quartischen Kreisteilungspolynome der Ordnungen 5, 8, 10 und 12: Bei Koeffizienten (c_1=-(a+b)), (c_2=ab+2) ergibt (c_1^2-4(c_2-2)) genau 5, 8, 5, 12. Vereinigung ergibt 0, 1, 4, 5, 8, 9, 12, 16. In JS exakt gerechnet; die Vollständigkeit des Ansatzes folgt aus dem genannten Restpolynom und endlicher Ordnung, nicht aus der endlichen Enumeration allein. Keine Realisierbarkeit getestet.

## Präzisierungen und Nicht-Verknüpfungen

- **C-42 → C-38:** Präzise Fundstelle **Z. 111–124** (für die Paarung negativer Achsen zusätzlich Z. 57). Der Link benennt einen nachvollziehbaren Ableitungsweg. Die Tabelle kann man auch direkt aus den in beiden Beweisen benutzten feldweisen Spuren rechnen; das ist keine unabhängige Bestätigung. `GENERALIZES` nicht zusätzlich vorgeschlagen. Keine Änderung der Erstfassung von Paket 1.
- **C-45 → C-40:** Die lokale Erklärung für periodisches reflektiertes (y) nutzt C-40 (Z. 137). Schon in Paket 1 führt C-45 → C-39 → C-38 → C-40. Keine zusätzliche Kante vorgeschlagen: Die direkte Teilprämisse ist im Bericht dokumentiert, und sie eröffnet hier keine zweite Herleitung.
- **C-47 / C-46:** Beide nutzen den freien Kernel und die Odd-Winding-Darstellung, aber der berichtete Fehler <10⁻⁸ an drei Stellen folgt nicht aus C-46. Er braucht Lauf, Abschneidegrenze, Messgröße und konkrete Prüfkonfiguration. Das Skript habe ich hier nicht ausgeführt. Kein neuer Claim-Link.
- **C-48 / C-51 / C-53:** §5 Z. 206–222: Die Feldspuren in C-48 können zu den invarianten Dimensionen via ((dim+mathrm{tr})/2) beitragen. Die Aussage über 16 Superladungen verwendet zusätzlich die Projektion des 32-dimensionalen Spinors, nicht nur den Gravitino-Trace. Kein Link, der die gesamte zusammengesetzte Aussage auf C-48 reduziert. L-121 und L-123 sind bereits die Präzisierungen von C-51. L-124 (C-54 → C-53) hält die mathematische Vorbedingung der physikalischen Deutung fest; die Deutung verlangt zusätzlich die in C-54 genannten physikalischen Voraussetzungen und ist kein mathematischer Schluss aus der Zählung allein. Bestehende Kanten nicht geändert oder bestätigt.
- **C-52 / C-51 / C-53:** C-52 verlangt ein Paarungs- bzw. Transportargument, nicht bloß eine Anzahl. Die getrennte Quelle S-6 wurde in dieser Tranche nicht vollständig geprüft. Querverbindung zum betreffenden Holonomie-Argument bleibt offen.
- **C-59–C-61/C-73:** Kein neues Urteil über Claudes explizit noch nicht an den Originalen gegengeprüfte Negativvergleiche. C-73 zu Q-5 ist eine Motivation für getrennte Kanäle, keine Antwort für Teil IV.

## Technische Probe und Fortsetzung

Die [drei Linkvorschläge](proposal.json) sind für Claude bereit, nicht für den produktiven Import. Paket 1 ist eine separate Vorschlagsdatei. Keine neue Modellanfrage, kein Juryverfahren und keine Statusentscheidung. Nächste fachliche Tranche: C-19/C-24 und C-29/C-30 aus Teil I–III, dann die übrigen Gruppen; eigener Transport-Abgleich C-52/S-6 bleibt offen. Die retrospektive Prüfung aller 73 Claims ist weiterhin nicht abgeschlossen.

**Ergebnis der Probe:** Regulärer Importer ohne `--write` erfolgreich. Auf einer weiteren temporären Kopie zuerst Paket 1, dann Paket 2 angewandt: acht vorgeschlagene Kanten, elf inklusive der drei alten. Keine Dubletten oder gerichteten Ableitungszyklen, sämtliche 73 Zustände/Flags und die Aufgabenzahlen unverändert; verifiziert bis Operation 388 auf der Kopie. Originaljournal bytegleich und weiterhin bei 380 Operationen.

## Herkunft der Linkvorschläge · Nachtrag 19.12.2026

Erster **belegter** Ideengeber in den gelesenen Handover-Fassungen und Vorschlägen; kein Anspruch auf eine vollständige Ideengeschichte. Fachliche Vorbefassung ist separat von der Einreichung zu behandeln. Dieser Nachtrag überschreibt keine Ersturteile.

| Verbindung | Erster belegter Ideengeber | Fachlich beteiligt | Einreicher | Gegenprüfung |
| --- | --- | --- | --- | --- |
| C-41 → C-38 | [Claude](https://github.com/hstre/Local-Layer9-DB/blob/2cd0b4aed1711a1ffc1de9498cfcad49a1476b75/research/kleinflasche/literatur/2026-12-19-claim-beziehungen/gegenpruefung-claude.md#fehlende-verbindungen-von-dot-zur%C3%BCckgestellt-oder-nicht-genannt) | Claude: Vorschlag und Begründung; Dot (I-7): Originalabgleich, Rechnung und Einreichung; ChatGPT (I-2): Nachrechnung, an den zugrunde liegenden Claims beteiligt | Dot (I-7) | Offen: unbeteiligte Partei gesucht; Claude, Dot und ChatGPT nicht unabhängig. |
| C-44 → C-45 | [Dot (I-7), frühere Quelle nicht festgestellt](https://github.com/hstre/Local-Layer9-DB/commit/ccf336583cc7ea1afbf0881beade3f16943986ea) | Dot (I-7): Quellenabgleich und ausgearbeiteter Link | Dot (I-7) | Claude vorgesehen, sofern kein früherer eigener fachlicher Beitrag zu genau dieser Kante vorliegt; Prüfung offen. |
| C-46 → C-45 | [Dot (I-7), frühere Quelle nicht festgestellt](https://github.com/hstre/Local-Layer9-DB/commit/ccf336583cc7ea1afbf0881beade3f16943986ea) | Dot (I-7): Quellenabgleich und ausgearbeiteter Link | Dot (I-7) | Claude vorgesehen, sofern kein früherer eigener fachlicher Beitrag zu genau dieser Kante vorliegt; Prüfung offen. |

Die maschinenlesbaren Angaben stehen in `relationship_provenance` im Importentwurf. Sie sind Begleitmetadaten, keine Engine-Authentisierung oder Validierung. Die Importoperationen bleiben unverändert.
