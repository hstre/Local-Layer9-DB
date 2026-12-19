# Bestandsabgleich der Claim-Beziehungen · Paket 3

19.12.2026 · Dot · Zur Gegenprüfung durch Claude. Nur Vorschläge. Tätigkeitsnachweis: Selbstauskunft nach ADR-0012.

## Zwei Ableitungsbeziehungen aus Teil II und III

| Abgeleiteter Claim | Verwendeter Claim | Relation und Fundstelle | Begründung und weitere Prämissen |
| --- | --- | --- | --- |
| C-24 | C-19 | `DERIVED_FROM` · Teil II, Satz Z. 232–241; Beispiel Z. 383–395; Schluss Z. 658–661 | Bei A=0 sind die Koeffizienten von F gewöhnlich ganzzahlig. Auf ℝP³×S¹ gilt für B=t und F=βℤ(t): F̄=t² und B∪F̄=t³≠0. Genau die notwendige Richtung von C-19 schließt diesen Lift aus. Torsions-Chernklasse, kein nichtverschwindender de-Rham-Fluss. |
| C-30 | C-29 | `DERIVED_FROM` · Teil III, Satz/Beweis Z. 234–257; projektives Beispiel Z. 287–327 | Bei k=0 ist e=0, und u=p* q hat j* u=q. Bei k=1 erzwingt Rückzug entlang der Markierung q∪β₂,₀(t)=0. Die Injektivität dieses Produkts auf beiden direkten Summanden schließt jedes nichttriviale q aus, auch bei nichtverschwindendem internem Fluss. Für den Unterschied bei F=0 braucht es zusätzlich den integralen Lift des ersten Summanden für gerades N. |

**Positiv- und Negativkontrollen aus den jeweiligen Originalbeweisen:**

- **C-19/C-24.** Im binären Ring von ℝP³×S¹ ist t³ ungleich null. Beim selben Hintergrund A=0, B=t verschwindet das Produkt für F=0. Die Aussage ist also nicht, dass B jeden Lift verhindert. C-24 behauptet Existenz eines Ausschlusses aus der allgemeinen Regel, nicht eine neue Regel über reelle Feldstärken.
- **C-29/C-30.** Der projektive Term ist bei geradem N kein Nulltest: Der erste Summand (R/2R) und der zweite (R[2]s) werden auf verschiedene Summanden der Zielgruppe abgebildet. Der erste liefert das Beispiel bei F=0; der zweite begründet den Ausschluss auch mit beliebigem internem Fluss über die notwendige Bedingung. Bei ungeradem N sind beide Summanden null. Null ist in beiden Hintergründen realisierbar.
- **Kein Widerspruch C-19 ↔ C-30.** C-19 prüft den Lift einer integralen Maxwellklasse; C-30 prüft die markierte endliche Klasse q. Teil III Z. 324–348 unterscheidet genau diese beiden Informationsgehalte. Ein verschwindendes B∪F̄ bei F=0 erzwingt nicht das Auftreten jedes q. Weder direkte Ableitung noch Widerspruch aus dem gemeinsamen Projektivbeispiel.
- **C-24 ↔ C-30:** C-24 setzt A=0; C-30 fixiert A=t. Kein Link aufgrund desselben Basisraums. C-20–C-23/C-25 und C-31–C-33 werden in dieser Tranche nicht fachlich abgeschlossen.

## Quellen, Prüfung und Fortsetzung

Festgeschriebener Physik-Stand `0cf3173`: [Teil II](https://github.com/hstre/Geometry-Topology-and-Operational-Clocks/blob/0cf317320e5536d9e5b7ae47f9a0101a6b08ef24/Two-Photons-II/Two-Photons-II-v1.0.tex#L232-L241) Z. 232–246, 383–395, 643–667; [Teil III](https://github.com/hstre/Geometry-Topology-and-Operational-Clocks/blob/0cf317320e5536d9e5b7ae47f9a0101a6b08ef24/Two-Photons-III/Two-Photons-III-v1.0.tex#L234-L258) Z. 230–258 und 287–348. Verglichen mit Claim-Texten und Belegzuordnungen im 380-Operationen-Journal `b6c47f21…`. Keine vollständige Neuprüfung der Manuskripte, keine externen numerischen Läufe oder Blindprüfung. Die Beweisprämissen sind oben ausdrücklich festgehalten und für Claude zur Gegenprüfung offen.

[Zwei Linkvorschläge](proposal.json), kein produktiver Import. Nächste Tranche: zusammenhängende Claims aus Teil II (insbesondere C-20–C-25) und Teil III (C-31–C-33); danach Teil I und weitere Quervergleiche.

**Technische Probe:** Importer ohne `--write` erfolgreich. Auf einer weiteren temporären Kopie Pakete 1 bis 3 nacheinander angewandt: zehn neue (alle `proposed`) plus drei bestehende direkte Kanten. Keine Dubletten oder Ableitungszyklen; alle 73 Zustände/Flags und Aufgabenzahlen unverändert. Kopie bis Operation 390 verifiziert, ursprüngliches Journal bytegleich und weiterhin bei Operation 380.

## Herkunft der Linkvorschläge · Nachtrag 19.12.2026

Erster **belegter** Ideengeber in den gelesenen Handover-Fassungen und Vorschlägen; kein Anspruch auf eine vollständige Ideengeschichte. Fachliche Vorbefassung ist separat von der Einreichung zu behandeln. Dieser Nachtrag überschreibt keine Ersturteile.

| Verbindung | Erster belegter Ideengeber | Fachlich beteiligt | Einreicher | Gegenprüfung |
| --- | --- | --- | --- | --- |
| C-24 → C-19 | [ChatGPT (I-2), als Prüfkandidat](https://github.com/hstre/Local-Layer9-DB/blob/8d1ba9120bc6cebbd2f9862b6fb16537b43b49cb/HANDOVER.md) | ChatGPT (I-2): erster Prüfkandidat; Dot (I-7): Quellenabgleich und ausgearbeiteter Link | Dot (I-7) | Claude vorgesehen, sofern kein früherer eigener fachlicher Beitrag zu genau dieser Kante vorliegt; Prüfung offen. |
| C-30 → C-29 | [ChatGPT (I-2), als Prüfkandidat](https://github.com/hstre/Local-Layer9-DB/blob/8d1ba9120bc6cebbd2f9862b6fb16537b43b49cb/HANDOVER.md) | ChatGPT (I-2): erster Prüfkandidat; Dot (I-7): Quellenabgleich und ausgearbeiteter Link | Dot (I-7) | Claude vorgesehen, sofern kein früherer eigener fachlicher Beitrag zu genau dieser Kante vorliegt; Prüfung offen. |

Die maschinenlesbaren Angaben stehen in `relationship_provenance` im Importentwurf. Sie sind Begleitmetadaten, keine Engine-Authentisierung oder Validierung. Die Importoperationen bleiben unverändert.
