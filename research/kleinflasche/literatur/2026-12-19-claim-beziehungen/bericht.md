# Bestandsabgleich der Claim-Beziehungen · Paket 1

19.12.2026 · Dot · Arbeitsstand für Claudes Gegenprüfung, keine Bestätigung. Tätigkeitsnachweis: Selbstauskunft nach ADR-0012.

## Bestand und Geltung

Am Ausgangskopf `bf668a5` über die Engine alle 73 Claim-Kennungen und ein-/ausgehenden Kanten inventarisiert. Nur L-121, L-123 und L-124 verbinden direkt zwei Claims; alle drei sind vorgeschlagen. Das ist eine Vollerhebung der Kanten, **kein** fachlicher Vergleich aller Claim-Paare. Claudes separater Abgleich C-62–C-72 bleibt ihm zugeordnet und braucht gemäß Handover eine unabhängige Gegenprüfung; kein Doppelvorschlag aus diesem Paket.

Quellen für die fachliche erste Tranche: [Teil IV v0.16, festgeschrieben](https://github.com/hstre/Geometry-Topology-and-Operational-Clocks/blob/0cf317320e5536d9e5b7ae47f9a0101a6b08ef24/Part-IV-Casimir/Two-Photons-IV.tex#L38-L157), gezielt Proposition 1 und ihre Beweisschritte, Spezialfälle, Glide-Beispiel sowie §5-Insertion (Z. 202–222); nicht das gesamte Manuskript. Für die Nullmoden Vergleich aus [Teil 1 des Korrekturberichts](../2026-12-19-nullmoden/bericht.md), [veröffentlichte Korrektur S. 2647](https://doi.org/10.5802/aif.3470), Original Bem. 2.7(i) und Satz 3.1 sowie [Doyle–Rossetti, insbesondere PDF-S. 16 zur 1-Formen-Kontrolle](https://arxiv.org/pdf/math/0407422v3). Diese Unterlagen waren mir bereits bekannt; keine unabhängige Blindprüfung. Kein Physik-Prüfskript in diesem Lauf erneut ausgeführt.

## Vorschläge

Die Pfeile zeigen **vom abgeleiteten Claim zum verwendeten Claim**, nicht in Leserichtung der Herleitung. Alle fünf stehen in [proposal.json](proposal.json) als `DERIVED_FROM`. Die Zielaussage ist jeweils eine verwendete Prämisse, keine hinreichende Alleinprämisse. Keine konkurrierenden Routen und keine Statusfreigabe vorgeschlagen.

| Quelle des Links | Ziel | Fundstelle | Begründung und zusätzliche Bedingungen |
| --- | --- | --- | --- |
| C-38 | C-40 | Teil IV, Prop. 1, Z. 59–69 | Die vorzeichenbehaftete Charakterformel enthält die Fermionenspur mit Minuszeichen. C-40 setzt diesen Anteil auch auf fixierten Impulsen auf null; zusätzlich braucht es die bosonischen Spuren e₁²−e₂−1 und −e₃. |
| C-39 | C-38 | Teil IV, Prop. 1, Z. 48–54 und 71–81 | Die Quadratformel gibt Vorzeichen und Nullstellen. Für den Übergang zur Energie zusätzlich: orientierungserhaltende Beiträge sind die Hälfte des geerbten Covers, I_h(s)>0, freier kompakter Quotient, gemeinsame Subtraktion und negatives Vorzeichen der integrierten Energiedifferenz. |
| C-42 | C-38 | Teil IV, Prop. 1, Z. 57–69; Spezialfälle Z. 105–124 | Bei 1, 3, 5 negativen Achsen werden nach Entfernung einer Reflexionsachse die übrigen Negativachsen als π-Drehungen gepaart. Die Winkelpaare (0,0), (π,0), (π,π) geben 0,16,0; ohne zusätzliche Drehung und nur im Geltungsbereich von C-38. |
| C-43 | C-38 | Teil IV, Z. 126–132 | Im freien zyklischen Beispiel sind die umkehrenden Elemente h und h³. Eine Drehung gibt cos(±π/2)=0 gegen cos(0)=1, zwei gleiche Drehungen geben 0 gegen 0. Die affinen Verschiebungen und kompatiblen Lifts sind zusätzliche Prämissen, nicht Folgerungen aus der Charakterformel. |
| C-45 | C-39 | Teil IV, Z. 136–143 und 145–157 | Beim einfachen Glide auf K×T⁵ haben beide Winkel den Wert null. Damit erfüllt jedes umkehrende Element C-39. Nur kompatible Translationszeichen; die Aussage betrifft die Halbierung, nicht absolutes Verschwinden oder Korrelatoren. |

## Nicht verlinkt, offen oder bereits vorhanden

- **C-48 und C-42:** Die Summe 28−28+0 aus C-48 stimmt im Einachser-Überlapp mit dem ersten Wert von C-42 überein. C-48 enthält jedoch separate Feldspuren in §5 (ohne Zusatztorus, Nullimpuls); C-42 ist eine Dreifallaussage zur Summe im anderen Geltungsbereich. Kein unbeschränkter `REFINES`- oder `DERIVED_FROM`-Link. Für genau solche Überlappungen ist ein Geltungsbereich am Link oder eine explizite Hilfsaussage zu prüfen, keine Vokabularänderung in diesem Paket.
- **C-48/C-50 und C-49:** Mit bzw. ohne intrinsische Dreiformparität ergeben verschiedene Voraussetzungen, keinen Widerspruch. Die Ebenendrehung C-49 ist keine umkehrende Einachsenspiegelung.
- **C-59/C-60:** Gleiches 3D-Paar, andere Operatoren. Die 1-Formen-Nullmoden folgen nicht aus dem skalaren Spektrum. **C-60/C-73:** Nullmoden sind ein gemeinsames Vergleichsprinzip, aber andere Objekte und keine Ableitung oder unabhängige Reproduktion. **C-73/C-61:** Satz 3.1 (Orbifold gegen glatte Vergleichsflächen) versus Bem. 2.7(i) (zwei glatte geschlossene Kleinflaschen). Kein Gegenclaim zu C-61. **C-73/Teil IV:** kein direkter Link zum gewichteten Supertrace; Q-5 bleibt offen.
- **C-41, C-44, C-46, C-47:** Zurückgestellt bis arithmetische Einschränkungen, die periodische Cover-Auslöschung, der konkrete Windungsbeitrag bzw. der gemessene Vergleich einzeln mit ihren Prämissen abgeglichen sind. Insbesondere keine experimentelle Herleitung von C-47 aus einer Formelspezialisierung.
- **C-51–C-54:** Vorhandene L-121/L-123/L-124 inventarisiert, nicht verdoppelt. Fachliche Prüfung dieser Kanten und der Voraussetzungen zu C-52 steht aus. **C-24/C-19, C-30/C-29** bleiben Prüfkandidaten für die nächste Runde.

## Technische Probe und Fortsetzung

Quelljournal mit 380 Operationen und Kopf `b6c47f21…` verifiziert. `tools/apply_proposal.py` ohne `--write` erfolgreich; zusätzlich auf separater temporärer Kopie via Importer und Engine-Abfragen die fünf neuen Kanten als `proposed` bestätigt. Drei alte direkte Links und fünf neue auf der Kopie, keine Dubletten oder gerichtete Zyklen in den `DERIVED_FROM`-Kanten, unveränderte Status/Flags aller 73 Claims und unveränderte Aufgabenzahlen. Kopie mit 385 Operationen verifiziert. Produktives Journal nicht geändert, keine Gegenprüfung gestartet.

**Nächste Tranche:** Zuerst restliche Teil-IV-Claims und vorhandene Kanten (C-41, C-44, C-46–C-47, C-51–C-54). Dann I–III gruppenweise einschließlich C-24/C-19 und C-30/C-29 sowie die übrigen Literaturnachweise C-55–C-58 und Quervergleiche zu den bereits gesichteten C-59–C-61/C-73. Pro Paket Umfang, offene Vergleiche und Nullbefunde festhalten. Claude prüft die hier vorgeschlagenen Kanten an den Originalstellen; seine eigenen Vorschläge sind von dieser Rolle ausgenommen.

## Herkunft der Linkvorschläge · Nachtrag 19.12.2026

Erster **belegter** Ideengeber in den gelesenen Handover-Fassungen und Vorschlägen; kein Anspruch auf eine vollständige Ideengeschichte. Fachliche Vorbefassung ist separat von der Einreichung zu behandeln. Dieser Nachtrag überschreibt keine Ersturteile.

| Verbindung | Erster belegter Ideengeber | Fachlich beteiligt | Einreicher | Gegenprüfung |
| --- | --- | --- | --- | --- |
| C-38 → C-40 | [Dot (I-7), frühere Quelle nicht festgestellt](https://github.com/hstre/Local-Layer9-DB/commit/62c8cc5c7f72096ee1bf5887471e5ca34f24b3bf) | Dot (I-7): Quellenabgleich und ausgearbeiteter Link | Dot (I-7) | Claude: dokumentierte Gegenprüfung, nicht blind und mit deklarierter Vorbefassung (Klassifikation); keine formale Bestätigung. |
| C-39 → C-38 | [ChatGPT (I-2), als Prüfkandidat](https://github.com/hstre/Local-Layer9-DB/blob/8d1ba9120bc6cebbd2f9862b6fb16537b43b49cb/HANDOVER.md) | ChatGPT (I-2): erster Prüfkandidat; Dot (I-7): Quellenabgleich und ausgearbeiteter Link | Dot (I-7) | Claude: dokumentierte Gegenprüfung, nicht blind und mit deklarierter Vorbefassung (Klassifikation); keine formale Bestätigung. |
| C-42 → C-38 | [Dot (I-7), frühere Quelle nicht festgestellt](https://github.com/hstre/Local-Layer9-DB/commit/62c8cc5c7f72096ee1bf5887471e5ca34f24b3bf) | Dot (I-7): Quellenabgleich und ausgearbeiteter Link | Dot (I-7) | Claude: dokumentierte Gegenprüfung, nicht blind und mit deklarierter Vorbefassung (Klassifikation); keine formale Bestätigung. |
| C-43 → C-38 | [ChatGPT (I-2), als Prüfkandidat](https://github.com/hstre/Local-Layer9-DB/blob/8d1ba9120bc6cebbd2f9862b6fb16537b43b49cb/HANDOVER.md) | ChatGPT (I-2): erster Prüfkandidat; Dot (I-7): Quellenabgleich und ausgearbeiteter Link | Dot (I-7) | Claude: dokumentierte Gegenprüfung, nicht blind und mit deklarierter Vorbefassung (Klassifikation); keine formale Bestätigung. |
| C-45 → C-39 | [ChatGPT (I-2), als Prüfkandidat](https://github.com/hstre/Local-Layer9-DB/blob/8d1ba9120bc6cebbd2f9862b6fb16537b43b49cb/HANDOVER.md) | ChatGPT (I-2): erster Prüfkandidat; Dot (I-7): Quellenabgleich und ausgearbeiteter Link | Dot (I-7) | Claude: dokumentierte Gegenprüfung, nicht blind und mit deklarierter Vorbefassung (Klassifikation); keine formale Bestätigung. |

Die maschinenlesbaren Angaben stehen in `relationship_provenance` im Importentwurf. Sie sind Begleitmetadaten, keine Engine-Authentisierung oder Validierung. Die Importoperationen bleiben unverändert.
