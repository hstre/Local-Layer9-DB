# Aufgabe 2 · Formalisierungsprüfung C-48 (FORMALIZATION_CHECK)

**Für:** ein Modell, das weder C-48 noch die Prüfungen U-1, U-2 und U-9 verfasst hat. Nicht
ChatGPT (I-2) und nicht Claude (I-3/I-4).
**Aufgabenschlüssel:**
- `task:ad5bc53fb46b966a17b26cfb74ce5a61` (U-1)
- `task:cdf8a82f20f9c2cd9d8600ea5686c074` (U-2)
- `task:8ed99f753f3232bd07680a1e5b9d476c` (U-9)

Alle drei Prüfungen tragen denselben Formaltext, Hash `482f035b…`. Ein Urteil gilt deshalb für
alle drei; es wird je Prüfung eingetragen.

---

**Text zum Kopieren:**

Du prüfst, ob eine formale Aussage dasselbe sagt wie eine Behauptung, mit demselben
Geltungsbereich, denselben Annahmen und Definitionen. Ob sie wahr ist, ist hier nicht die Frage.

Behauptung (C-48):
> Eine einzelne Spiegelung mit intrinsisch ungerader Dreiform liefert (28,−28,0).

Geltungsbereich und Annahme:
> Beispiel IV §5 ohne Zusatztorus, neun transversale Richtungen, interner Nullimpuls, Reihenfolge
> Metrik, Dreiform, Gravitino.

Formale Aussage:
> Let g = diag(-1, 1^8) in O(9) act on the light-cone little-group representations of the free
> 11D multiplet. With intrinsically odd three-form (parity det g) and Pin lift ±n·Γ:
> tr_{Sym²₀ V} g = 28, tr_{Λ³V ⊗ det} g = −28, tr_{gamma-traceless V ⊗ S} g = 0.

Bitte beantworte:
1. **Urteil:** `faithful` oder `unfaithful`.
2. **Begründung.** Achte besonders auf diese Punkte:
   - Entspricht „einzelne Spiegelung“ g = diag(−1, 1⁸) auf den neun transversalen Richtungen?
   - Ist „intrinsisch ungerade Dreiform“ korrekt als Λ³V ⊗ det übersetzt?
   - Ist „Gravitino“ korrekt als gamma-spurfreier Teil von V ⊗ S (128 Komponenten) übersetzt?
   - Wird der Spin-Lift (±n·Γ) passend gewählt, und spielt sein Vorzeichen für die Spur eine
     Rolle?
   - Fehlen „interner Nullimpuls“ oder „ohne Zusatztorus“ in der formalen Aussage, und ist das
     erheblich?
   - Sagt die formale Aussage mehr oder weniger als die Behauptung?
3. **Arbeitsnachweis (Selbstauskunft):** Was hast du tatsächlich nachgeprüft, was hast du nur
   übernommen? Hast du selbst gerechnet, und wenn ja, was?
