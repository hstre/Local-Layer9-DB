# Aufgabe 4 · Methodenprüfung M-1, M-2, M-3 (METHOD_EXAMINATION)

**Für:** ein Modell, das keine der Methoden verfasst hat. Nicht Claude (I-3, Autor von M-1 und
M-2), nicht ChatGPT (I-2, Autor von M-3).

**Reihenfolge:**
- Die Aufgaben erscheinen im Arbeitsvorrat erst nach der Reproduktion (`kleinflasche-reproduce`).
- Eine Methodenprüfung ist kein Blindverfahren: Das prüfende Modell sieht Code und Ausgabe.
- Wer eine Methode prüft, ist danach für Aufgabe 3 (unabhängige Herleitung) vorbefasst. Bitte
  dafür **ein anderes Modell** einsetzen als für Aufgabe 3. Oder Aufgabe 3 zuerst erledigen.

---

**Text zum Kopieren (je Methode einmal, mit der jeweiligen Datei):**

Du prüfst die Eignung einer Rechenmethode. Es geht nicht darum, ob die Behauptung stimmt, die die
Methode prüft. Prüfe:
- ob das Programm tatsächlich berechnet, was seine Beschreibung behauptet;
- ob seine Voraussetzungen und Grenzen zutreffend angegeben sind;
- für welchen Geltungsbereich es geeignet ist.

Methode: <M-1 | M-2 | M-3>

Prinzip (laut Autor): <aus dem Methodeneintrag einsetzen, siehe README>

Voraussetzungen (laut Autor): <aus dem Methodeneintrag>

Grenzen (laut Autor): <aus dem Methodeneintrag>

Datei: im öffentlichen Repository hstre/Local-Layer9-DB, <Pfad>, sha256 <Hash>. Der vollständige
Code folgt unten.

<Code einfügen>

Bitte beantworte:
1. **Urteil:** `fit` (geeignet), `unfit` (ungeeignet) oder `limited` (nur eingeschränkt
   geeignet, Grenzen benennen).
2. **Begründung:**
   - Was berechnet der Code wirklich?
   - Was ist analytisch gesetzt statt berechnet?
   - Welche Konventionen fließen ein? Gemeint sind Parität der Dreiform, Spin-Lift und
     Feldinhalt.
   - Gibt es Fehler?
3. **Geltungsbereich:** Für welche Aussagen ist die Methode geeignet?
4. **Arbeitsnachweis (Selbstauskunft):** Hast du den gesamten Code gelesen? Hast du ihn
   ausgeführt? Welche Teile hast du nur überflogen?
