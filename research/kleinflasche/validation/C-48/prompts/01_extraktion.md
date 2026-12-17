# Aufgabe 1 · Extraktionsprüfung C-48 (EXTRACTION_CHECK)

**Für:** ein Modell, das C-48 weder extrahiert noch geprüft hat. Nicht ChatGPT: ChatGPT (I-2) hat
extrahiert. Nicht Claude (I-3/I-4): Claude ist vorbefasst.
**Aufgabenschlüssel:** `task:5ee593b07b12dd35c4fb0ea7c1a01e1f` (Link L-98, Beleg E-49)

---

**Text zum Kopieren:**

Du prüfst, ob eine aus einem Manuskript extrahierte Aussage die Quelle getreu wiedergibt. Es geht
nicht darum, ob die Aussage mathematisch stimmt. Es geht nur darum, ob die Quelle das sagt, was
die Extraktion behauptet, mit demselben Geltungsbereich und denselben Voraussetzungen.

Extrahierte Aussage (C-48):
> Eine einzelne Spiegelung mit intrinsisch ungerader Dreiform liefert (28,−28,0).

Angegebener Geltungsbereich und Annahme (A-9):
> Beispiel IV §5 ohne Zusatztorus, neun transversale Richtungen, interner Nullimpuls, Reihenfolge
> Metrik, Dreiform, Gravitino.

Quelle: `Two-Photons-IV.tex`, Zeilen 206–218, im öffentlichen Repository
https://github.com/hstre/Geometry-Topology-and-Operational-Clocks/blob/0cf317320e5536d9e5b7ae47f9a0101a6b08ef24/Part-IV-Casimir/Two-Photons-IV.tex#L206-L218

Lies bitte die Quelle selbst, wenn du Zugriff hast. Falls nicht, steht hier der Wortlaut
(Commit 0cf3173, Zeilen 206–218):

```latex
\textbf{Matching the dimensions.} Their internal space is two-dimensional. Here we repeat the polarization count directly for nine noncompact dimensions and $K$, without the spectator five-torus. Seven external transverse axes and two internal axes still give nine physical transverse directions. Equation (4.54) therefore extends to $\mathrm{diag}(-1,1^8)$ when all external coordinates are fixed. The following entries are traces at zero internal momentum, where the translation phase is one.
\begin{center}
\begin{tabular}{lrrrr}
\toprule
Action & $44$ & $84$ & $128$ & even bosons\\
\midrule
Single reflection, odd three-form & 28 & $-28$ & 0 & 64\\
Single reflection, ordinary three-form & 28 & 28 & 0 & 92\\
Plane rotation by $\pi$ & 16 & 0 & 0 & 72\\
\bottomrule
\end{tabular}
\end{center}
```

Bitte beantworte:
1. **Urteil:** `faithful` (getreu) oder `unfaithful` (nicht getreu).
2. **Begründung:** Stimmen Werte, Reihenfolge (44 → Metrik, 84 → Dreiform, 128 → Gravitino),
   die Bedingung „intrinsisch ungerade Dreiform“, „ohne Zusatztorus“, „neun transversale
   Richtungen“ und „interner Nullimpuls“ mit der Quelle überein? Fehlt eine Voraussetzung der
   Quelle in der Extraktion, oder fügt die Extraktion etwas hinzu?
3. **Arbeitsnachweis (Selbstauskunft):** Hast du die Quelle über den Link selbst geöffnet, oder
   nur den Wortlaut oben gelesen? Welche Zeilen hast du tatsächlich gesehen? Was hast du nicht
   geprüft? Bitte nichts beschönigen. Eine Lücke offen zu benennen ist hier ausdrücklich
   erwünscht.
