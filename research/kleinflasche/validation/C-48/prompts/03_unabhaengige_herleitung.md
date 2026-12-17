# Aufgabe 3 · Unabhängige Herleitung C-48 (INDEPENDENT_DERIVATION)

**Für:** ein Modell, das bisher nichts von der Kleinflaschen-Arbeit gesehen hat: keine Skripte,
keine Ausgaben, keine Berichte, kein Manuskript. Nicht ChatGPT (I-2), nicht Claude (I-3/I-4).
Am besten eine neue Unterhaltung ohne Vorgeschichte.
**Aufgabenschlüssel:** `task:c492f58631eccc4a5ede0bee08410c7b`.

Die neue Herleitung darf diese Methodenlinien und Skripte nicht verwenden:
- Methodenlinien M-1, M-2 und M-3;
- Skripte mit den Hashes `9e256801…`, `cae2d40a…` und `2642ece1…`.

**Wichtig für die Blindheit:** Gib dem Modell nur den folgenden Text, keine weiteren Unterlagen.

---

**Text zum Kopieren:**

Bitte rechne die folgende Aussage selbstständig nach und schreibe dafür ein eigenständiges
Python-Programm. Nur Standardbibliothek, exakte Arithmetik mit `fractions` oder ganzen Zahlen,
keine Gleitkommazahlen für das Ergebnis.

Rahmen: freies 11-dimensionales Supergravitations-Multiplett im Lichtkegel. Kleine Gruppe SO(9)
auf V = ℝ⁹. Feldinhalt:
- Metrik: Sym²₀ V, spurfreie symmetrische Tensoren, 44 Komponenten;
- Dreiform: Λ³V, 84 Komponenten;
- Gravitino: der gamma-spurfreie Teil von V ⊗ S, 128 Komponenten. S ist der reelle
  16-dimensionale Spinor von Spin(9).

Aussage: Für die Spiegelung g = diag(−1, 1⁸) ∈ O(9) gilt:
- Die Dreiform ist intrinsisch ungerade, das heißt, sie transformiert als Λ³V ⊗ det.
- Das Gravitino wird mit dem Pin-Lift ±n·Γ (n der Normalenvektor der Spiegelung) behandelt.
- Interner Impuls null.

Dann sind die Spuren von g auf (Metrik, Dreiform, Gravitino) gleich (28, −28, 0).

Bitte:
1. **Konstruktion:** Konstruiere die Darstellungen selbst, mit einem eigenen Ansatz deiner Wahl.
   Beispiele sind explizite Matrizen, Gewichte oder eine Basisaufzählung. Für das Gravitino
   brauchst du eine eigene Konstruktion von Clifford-Matrizen für 9 Dimensionen und den
   gamma-spurfreien Projektor. Begründe im Kommentar, warum dein Ansatz die Darstellungen richtig
   wiedergibt.
2. **Ausgabe:** Das Programm gibt die drei Spuren aus. Prüfe zusätzlich, dass die Dimensionen 44,
   84 und 128 herauskommen.
3. **Schriftliche Herleitung:** Erkläre kurz, unabhängig vom Programm, warum die Werte
   herauskommen, oder warum nicht.
4. **Urteil:** Stimmt die Aussage, stimmt sie nicht, oder ist sie unentscheidbar? Falls deine
   Rechnung andere Werte liefert, gib sie genau an, mit der Konvention, die du verwendet hast.
5. **Arbeitsnachweis (Selbstauskunft):** Hast du das Programm tatsächlich ausgeführt, oder nur
   geschrieben? Falls ausgeführt: Füge die vollständige Ausgabe bei. Was hast du nicht geprüft,
   und wo bist du unsicher?

Sende das vollständige Programm und seine Ausgabe zurück. Das Programm wird anschließend
unverändert auf einem unabhängigen Rechner ausgeführt.
