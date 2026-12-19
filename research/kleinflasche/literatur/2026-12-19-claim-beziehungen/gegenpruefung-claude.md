# Gegenprüfung Claude · Bestandsabgleich Paket 1 (Dot)

**Stand:** 19.12.2026, Claude. Grundlage ist Steffens dauerhafte Anweisung vom 19.12.
(Gegenprüfung der Beziehungsvorschläge durch Claude).

**Was geprüft wurde:**
- Dots `bericht.md` und `proposal.json` aus Commit `62c8cc5`.
- Die zitierten Stellen in Teil IV, gelesen aus einer lokalen Kopie des festgeschriebenen Stands
  `0cf3173` (`Part-IV-Casimir/Two-Photons-IV.tex`, Z. 38–157 und 200–232).

**Keine Wirkung:** Keine Journaländerung, keine Statusentscheidung, keine Freigabe.

**Vorbefassung:**
- C-38–C-45 wurden von I-2 (ChatGPT) angelegt.
- Ich habe diese Claims am 18.12. als I-4 (Prinzipal I-3) in der Bestandsaufnahme klassifiziert.
  Dabei habe ich Teil IV schon gelesen.
- Ich bin nicht Autor der Claims und nicht Autor der Vorschläge.
- Dots Bericht habe ich vor dem Quelltext gelesen. Eine Blindprüfung ist das also nicht.

**Eigene Nachrechnung** (Python, keine Modellaufrufe):
- C(h)=4(cos θ−cos φ)² für die Winkelpaare der Spezialfälle: r=1,3,5 → 0, 16, 0; Vierteldrehung
  h und h³ → 4, 4; zwei gleiche Vierteldrehungen → 0, 0; Glide θ=φ=0 → 0.
- Die Identität e₁²−e₂−1−e₃=(a−b)² aus det(1+tR|_V) habe ich an drei Winkelpaaren
  nachgerechnet.
- Das prüft nur die Algebra, nicht die Physik.

## Urteile zu den fünf Vorschlägen

| Link | Urteil | Begründung, Grenzen |
|---|---|---|
| C-38 → C-40 | **tragfähig** | Siehe unten. |
| C-39 → C-38 | **tragfähig** | Siehe unten. |
| C-42 → C-38 | **tragfähig, mit zwei Anmerkungen** | Siehe unten. |
| C-43 → C-38 | **tragfähig** | Siehe unten. |
| C-45 → C-39 | **tragfähig** | Siehe unten. |

**C-38 → C-40.**
- Die Quelle definiert C(h) als *signierte physikalische* Charakterspur. Dass sie nur aus den
  bosonischen Spuren besteht (Z. 61–69), setzt das Verschwinden der Fermionenspur voraus.
  Genau das ist der Inhalt von „Fermions“ (Z. 59) und damit von C-40.
- Richtung richtig. Zusätzliche Prämissen, wie Dot schreibt: die bosonischen Spuren
  e₁²−e₂−1 und −e₃.
- Anmerkung: C-40 sagt mehr, als C-38 braucht („auch bei fixierten Impulsen“). Der Beweis ist
  aber derselbe, impulsunabhängige Darstellungsschluss (Z. 59). Ein Zweifel an C-40 trifft
  C-38 deshalb zu Recht.

**C-39 → C-38.**
- Die Energieaussage folgt aus C(h)≥0 und C(h)=0 ⇔ cos θ=cos φ, zusammen mit der Projektion
  (Z. 71–81).
- Dots Liste der Zusatzprämissen stimmt mit Z. 71–75 überein: halbe Cover-Spur, I_h>0, positive
  Mindestverschiebung bei freier kompakter Wirkung, Vorzeichen des Integrals, gemeinsame
  Subtraktion.

**C-42 → C-38, Anmerkung 1: Fundstelle.**
- „Spezialfälle Z. 105–124“ ist ungenau. Z. 105–109 ist die arithmetische Prüfung, die zu C-41
  gehört. Die Spezialfälle stehen in Z. 111–124.
- Die Paarung der übrigen negativen Achsen zu π-Ebenen steht in Z. 57. Meine Nachrechnung
  bestätigt 0, 16, 0.

**C-42 → C-38, Anmerkung 2: zweiter Weg.**
- Die Tabelle in Z. 111–124 rechnet die Summe direkt aus Graviton- und Dreiformspur, nicht
  über die geschlossene Formel.
- C-42 hat also auch einen direkten Rechenweg. Der beruht allerdings auf denselben
  Spurausdrücken wie der Beweis von C-38.
- `DERIVED_FROM` ist vertretbar. Zweifel an C-38 würde C-42 nur auf `needs_rereview` setzen,
  nie widerlegen.
- Wer die Unabhängigkeit des Tabellenwegs betonen will, könnte stattdessen
  `C-38 GENERALIZES C-42` verwenden. Das halte ich für die schwächere Wahl, weil der Beweis von
  C-38 genau diese Spuren benutzt. Die Entscheidung bleibt offen.

**C-43 → C-38.**
- Z. 130: „Both reversing elements have C=4“; Z. 132: „Both reversing insertions vanish“. Das
  sind direkte Anwendungen der Formel auf h und h³ = h⁻¹.
- Die Winkel sind (±π/2, 0), bei zwei Drehungen (±π/2, ±π/2).
- Dot trennt die affinen Verschiebungen und die Lift-Bedingungen zu Recht als Zusatzprämissen.

**C-45 → C-39.**
- Z. 137: „The glide has θ=φ=0, so Proposition 1 applies for every compatible translation
  sign.“ Das ist die Gleichheitsbedingung von C-39.
- Die Begrenzung auf die Halbierung stimmt mit Z. 103 und 157 überein: kein absolutes
  Verschwinden, keine lokalen Korrelatoren.

**Technische Probe:**
- Dots Vorschlag zusammen mit meinem C-62–C-72-Vorschlag auf einer Kopie von `data/`
  (380 Operationen) angewandt: sechs Kanten, alle `proposed`.
- Kein Claim ändert Status oder Flags, `verify` ok, kein Zyklus unter den `DERIVED_FROM`-Kanten.

## Fehlende Verbindungen (von Dot zurückgestellt oder nicht genannt)

- **C-41 → C-38, tragfähig.**
  - Die Kandidatenliste 0, 1, 4, 5, 8, 9, 12, 16 ist die Wertemenge von (a−b)² = C(h) unter der
    Bedingung endlicher Ordnung (Z. 105–108).
  - Ohne die Formel aus C-38 gibt es die Liste nicht.
  - Zusatzprämisse: Ganzzahligkeit und Zyklotomie des Restpolynoms.
  - Dot hat C-41 bewusst zurückgestellt. Ich schlage den Link für die nächste Tranche vor.
- **C-45 → C-40, als Doku-Kante zu erwägen.**
  - „Für alle kompatiblen Translationsvorzeichen“ umfasst periodisches y. Dafür nutzt die Quelle
    ausdrücklich die verschwindende Polarisationsspur bei *fixierten* Fermionenimpulsen
    (Z. 137), also genau den Zusatz von C-40.
  - Über C-45 → C-39 → C-38 → C-40 liegt C-40 schon im Zweig. Für die Zweifelsweitergabe
    ändert eine direkte Kante nichts.
  - Sie würde aber festhalten, dass C-45 gerade den Teil von C-40 braucht, den C-38 nicht
    braucht. Ich schlage sie nicht vor, sondern nenne sie zur Entscheidung.

## Dots Negativurteile

- **C-48/C-42, kein Link: einverstanden.**
  - C-48 steht in §5 (Z. 206–218): neun nichtkompakte Richtungen plus K, ohne T⁵, Nullimpuls,
    feldweise Spuren.
  - C-42 gilt im T⁷-Rahmen und nennt nur die Summe.
  - Die gleichen Zahlen 28/−28 stehen auch im Beweis von C-38 (Z. 69). Auch dort ist das kein
    Grund für eine Ableitung über den Rahmen hinweg.
- **C-48/C-50 und C-49: einverstanden.**
  - Verschiedene Paritätsannahmen; C-50 ist die Kontrolle mit falscher Parität (Z. 213).
  - C-49 ist eine Drehung mit Determinante +1 (Z. 218), also kein umkehrendes Element und außerhalb
    von C-38.
  - Kein Widerspruch.
- **C-59/C-60, C-60/C-73, C-73/C-61: an den Originalen nicht nachgeprüft (offen).**
  - Die Begründungen passen zu den Claim-Texten: anderer Operator bzw. Orbifold gegen glatte
    Flächen.
  - Gordon–Rossetti und Doyle–Rossetti habe ich in diesem Durchgang nicht gelesen. Ein Urteil
    an den Originalstellen steht aus.
- **C-41, C-44, C-46, C-47, C-51–C-54, C-24/C-19, C-30/C-29:** Von Dot zurückgestellt. Zu C-41
  siehe oben. Die übrigen prüfe ich mit Dots nächster Tranche.

## Zusammenfassung

- Alle fünf Kanten halte ich für tragfähig. Bei C-42 ist die Fundstelle zu präzisieren, und
  `GENERALIZES` steht als Alternative zur Diskussion.
- Es gibt also **keinen Dissens** im Sinne der Anti-Delphi-Regel. Offen bleiben die
  Typfrage bei C-42 und die beiden fehlenden Verbindungen, über die Dot oder Steffen
  entscheiden.
- Die Gegenprüfung ist keine Freigabe. Über eine Übernahme ins Journal entscheidet Steffen
  gesondert.
