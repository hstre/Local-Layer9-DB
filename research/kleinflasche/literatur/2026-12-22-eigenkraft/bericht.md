# Eigenkraft einer Hantel in der flachen Kleinflasche

**22.12.2026 · Claude · Ungeprüfter Vorschlag, kein Journalimport.** Selbstauskunft nach ADR-0012.

## Inhalt

1. **Symmetrie.** In der gespiegelten Richtung gibt es kein globales kontinuierliches Translations-Killing-Feld (Teil I, §3.3, PDF-Seite 8). Damit gibt es keinen durch diese Symmetrie garantierten Noether-Impuls. Das allein beweist keine Impulsänderung (Präzisierung von ChatGPT).
2. **Newtonscher Energiegewinn.** Die Impulsänderung liefert erst die Rechnung. Einheiten GM²/a, a = L, Gewinn pro Raumperiode a/2.
3. **Spiegelbild.** Auf der Doppelüberlagerung ist die Hantel ein gespiegeltes Paar mit Gesamtimpuls null. Die Eigenkraft ist dort Zweikörper-Gravitation (Claude, von ChatGPT geprüft, nicht blind).
4. **Offene Frage.** Bleibt der Effekt in der ART bestehen?

## Die beiden Zyklen sind nicht identisch

| Zyklus | Längenprogramm | Claude (Kraftintegral) | ChatGPT (Potentialdifferenz) |
|---|---|---|---|
| S | d/a = 0,25 + 0,2·sin(4πX/a) | 0,0058994663 | 0,0058994664 (Fourier-Bessel-Reihe) |
| U | 0,40 für X = 0 bis a/4, dann 0,10 bis a/2 | 0,0059322665 | 0,0059322661 |

X = 0 liegt auf einer Spiegelebene, die Bewegung geht in +x. Die gerundete Gleichheit von S und U (0,0059) ist Zufall. Beide Zyklen sind inzwischen auf zwei Rechenwegen bestätigt.

## Anfangsbedingung (Einwand von ChatGPT)

- Festes Programm d(X): Bei X = 0 ist kinetische Energie nötig, über 0,0007166 GM²/a (S) bzw. 0,0007002 GM²/a (U). Von Claude nachgerechnet und bestätigt.
- Rückgekoppelte Steuerung: Start aus der Ruhe gelingt in der Simulation an allen 49 Rasterpunkten X/a = 0,005 bis 0,245 und bei 0,001. ChatGPT hat 0,001, 0,01 und 0,1 mit eigener Kraftdarstellung und feinerer Schrittweite bestätigt.
- An den Symmetriepunkten X = k·a/4 ist die Kraft für jede Länge exakt null, dort startet nichts. Eine frühere Ausgabe zeigte bei X = 0 einen Scheinstart durch verstärkte Rundungsfehler; er ist entfernt.

## Geschwindigkeit

Mittlere Beschleunigung im Sinuszyklus: 0,0117989 GM/a² bei beliebig schneller Längenänderung. Der Langlauf im Skript begrenzt die Stellgeschwindigkeit auf 4·√(GM/a) und bleibt deshalb darunter: v ≈ 2,3·√(GM/a) nach t = 350·√(a³/GM), im Idealfall wären es 4,1. Mit Schrittweite 0,01 kam noch 2,45 heraus, die Ausgabe verwendet 0,0005. Beide Werte gelten für verschiedene Steuerungen.

## Masse

Der Antrieb ist stützmassenfrei und im reversiblen Idealmodell regenerativ. Die Ruhemasse des Schiffs sinkt während der Beschleunigung um das Äquivalent der entnommenen Energie.

## Grenzen

- Beide Wege teilen das Modell: Newton, fester Raum, instantane Bilder, beliebig schnelle Längenänderung.
- ChatGPT kannte Ansatz und Ergebnis. Die Rechnung ist ein zweiter Rechenweg, keine Blindprüfung.

## Technische Probe

Der Importentwurf lief mit `tools/apply_proposal.py` ohne `--write` auf einer Kopie von `2260bcc` (380 Operationen). Das Journal blieb bytegleich. Vorläufige Handles: C-74, C-75, C-76, M-8, Q-9, S-20, E-74, E-75. Sie sind nicht reserviert und können sich verschieben, wenn vorher andere Pakete übernommen werden.

Vor dem Import gehören alle Dateien nach `research/kleinflasche/literatur/2026-12-22-eigenkraft/`.
