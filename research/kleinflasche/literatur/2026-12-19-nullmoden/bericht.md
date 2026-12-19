# Kleinflaschen-Literatur: Nullmoden und skalarer Vergleichskanal

**19.12.2026 · Dot · Ungeprüfter Vorschlag, kein Journalimport.**  
**Tätigkeitsnachweis: Selbstauskunft nach ADR-0012.**

## 1. Korrektur zur bereits aufgenommenen Quelle S-16

Carolyn S. Gordon und Juan Pablo Rossetti, [Corrigendum](https://doi.org/10.5802/aif.3470), *Annales de l’Institut Fourier* 71(6), 2647–2648 (Bandjahr 2021; laut [Numdam](https://www.numdam.org/articles/10.5802/aif.3470/) erschienen am 01.07.2022). Publizierte und angenommene Korrektur derselben Autoren, keine unabhängige Bestätigung. Kein eigener arXiv-Identifikator verifiziert.

- **Autorenbefund, S. 2647 Nr. (i):** Der Vergleich in Satz 3.1 des [Artikels von 2003](https://www.numdam.org/item/10.5802/aif.2007.pdf) behauptete zu viel: Beim Quotienten des quadratischen Torus durch die Punktspiegelung fehlt der Eigenwert Null im gewöhnlichen 1-Formen-Kanal. Die drei Vergleichsflächen aus Beispiel 2.5 haben dort jeweils eine Nullmode; bei Rand gelten die Konventionen des Originals. Die positiven Spektren des ursprünglichen Vergleichs stimmen weiterhin überein. Das Corrigendum nennt separat die analoge Korrektur zur **Bemerkung nach** Satz 3.2; es zieht dessen eigentliche Beispiele nicht zurück. S. 2648 Nr. (ii) korrigiert Aussagen in Prop. 3.4, die hier nicht als Claim erfasst werden.
- **Abgleich mit C-61:** C-61 beruht auf zwei glatten geschlossenen Kleinflaschen in Bem. 2.7(i), S. 2305, nicht auf dem Vergleich mit dem Orbifold in §3. Das Korrekturblatt nennt Bem. 2.7(i) nicht. Direkte Nullmodenkontrolle für diesen Vergleich: Jede geschlossene flache Kleinflasche hat genau eine gewöhnliche harmonische 1-Form (parallele Richtung der Gleitspiegelung), während beim Orbifold beide konstanten Torus-1-Formen unter der Punktspiegelung ein Minuszeichen erhalten. Das beseitigt keine positiven Eigenwerte und lässt den bisherigen Paarvergleich unberührt. Keine Änderung der Bewertungen von C-61.
- **Für Q-5:** Nullmoden getrennt von positiven Eigenwerten und vom verwendeten physikalischen Summenausdruck erfassen. Eine Messung, die Nullmoden auslässt, kann zwei verschiedene Operatoren nicht anhand dieses Merkmals unterscheiden. Nicht behauptet: dieselbe Nullmode sei in Teil IV tatsächlich messbar oder für dessen Supertrace relevant.

## 2. Eigener Prüfentwurf zu Q-5: gewöhnliche Skalare

Der Befund, dass das gewöhnliche skalare Spektrum flache Kleinflaschen bis auf Isometrie bestimmt, ist **nicht neu**. Isangulov verweist in [Isospectral Flat 3-Manifolds, Einleitung und Referenz 11](https://arxiv.org/pdf/math/0401365) auf seine Arbeit *Isospectral flat Klein bottles*, Mat. Zamet. YAGU 7(2), 39–48 (2000), und führt Berger–Gauduchon–Mazet (1971) als früheren Beweis an. Den Aufsatz von 2000 und die genaue Buchstelle konnte ich nicht prüfen. Das Resultat wird hier nicht aus dem Sekundärverweis als neuer Autorenclaim importiert.

**Eigene, unabhängig zu prüfende Kurzherleitung für den rechteckigen Glide-Quotienten:** Auf dem Torus mit Perioden (a,b>0) wirke (g(x,y)=(-x,y+b/2)). Der Quotient ist frei; seine Fläche ist (ab/2). Bei unverdrillten Skalaren sind für (m=0) nur gerade (n) invariant; für jedes (m>0) und jedes ganzzahlige (n) bleibt aus dem Paar ((m,n),(-m,n)) genau ein invariantes Element. Die kleinste positive Eigenzahl ist daher das Minimum aus `4π²/a²` und `16π²/b²`. Je nachdem, ob die erste, zweite oder beide Größen minimal sind, beträgt ihre Multiplizität 1, 2 oder 3. Das bestimmt aus der ersten Eigenzahl mindestens eine der beiden **geordneten** Perioden; die zweite folgt aus der Fläche (Weyl-Gesetz). Bei Gleichheit gilt (b=2a). Die Rechnung setzt das gewöhnliche Spektrum in absoluten Einheiten sowie den angegebenen glatten, flachen Quotiententyp voraus; sie bestimmt keine Lift- oder Materieparameter.

**Kontrollen:** Eine JS-Enumeration der Fourier-Orbits für | m |,| n | ≤ 4 ergab für `(a,b) = (4,1), (1,4), (2,4)` die erwarteten Multiplizitäten 1, 2 und 3. Für das frühere Glide-Paar `(2,1)` und `(1,2)` ist die Fläche gleich, die erste skalare Eigenzahl aber π² bzw. 4π². Das ist eine begrenzte Kontrolle, kein unabhängiger Beweis oder Test der Teil-IV-Supertrace. Die Kurzherleitung bleibt ein eigener Vorschlag außerhalb des Importentwurfs.

## Geprüfter Umfang und nächster Schritt

Original: Korrekturseiten 2647–2648 (einschließlich Nr. (i) und (ii)), Originalartikel Bem. 2.7(i) und Satz 3.1 samt Beweis sowie die Bemerkung nach Satz 3.2, jeweils als gezielt abgerufener Volltextausschnitt. Ich habe nicht den gesamten Artikel, alle Zitationen oder alle Fassungen geprüft. Für Isangulov: Selbstverweis 2004/2008, Bibliografie, gezielte Suche nach der Originalarbeit; zbMATH-Zugriff über die Websuche fehlgeschlagen, Treffer beim Autoren-Upload zeigte vermischte Vorschautexte, deshalb nicht zum Beleg gemacht. Keine kostenpflichtigen Zugriffe, kein externer Kontakt, keine Jury. Nächster Schritt: die Phase/Repräsentation und Nullmodenbehandlung in Teil IV explizit mit diesen Vergleichskanälen abgleichen.

## Technische Probe

Gegen 375 Operationen (Kopf `92ad83ff…`, Git `f2c59cf`) abgeglichen:
Korrektur-DOI weder im Journal noch in den durchsuchten Forschungsdateien.
Publisher-PDF lokal heruntergeladen und gehasht, die Abschnitte zusätzlich
im extrahierten PDF-Text wiedergefunden. Der [Importentwurf](proposal.json)
lief mit dem regulären Importer **ohne** `--write` auf einer isolierten Kopie:
fünf Vorschlagsoperationen, dieselbe deklarierte Dot-Identität I-7, jeweils
eine zusätzliche Klassifikations- und Extraktionsaufgabe. Das Arbeitsjournal
blieb bytegleich. Die Probe belegt nur technische Einspielbarkeit, keine
inhaltliche Bestätigung und keine Freigabe zur Übernahme.
