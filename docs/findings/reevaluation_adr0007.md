# Neuauswertung der bezahlten Läufe mit Statuslogik 2 (ADR-0007)

Nur Lesen: Journale kopiert, Cache neu aufgebaut, `rules.derive(…, force_logic=2)`. Keine Modellaufrufe. Die Berichte und Journale der Läufe bleiben unverändert. ✓ = Status entspricht der Referenz, ✗ = widerspricht ihr, – = kein Urteil (strittig, offen in Prüfung, unvollständig).

Grenze: Technische Ausfälle wurden damals nicht journalisiert. Runden, die deshalb blind blieben, bleiben auch hier „in Prüfung“; Logik 2 kann sie nicht nachträglich als unvollständig erkennen.

## `49905138450-run`

| Aussage | Referenz | Status damals (Logik 1) | Status Logik 2 |
|---|---|---|---|
| K1-a | support | validated ✓ | validated ✓ |
| K2-a | refute | refuted ✓ | refuted ✓ |
| K3-a | refute | refuted ✓ | refuted ✓ |
| K4-a | support | in_review – | in_review – |
| K4-b | refute | in_review – | in_review – |
| K5-a | insufficient_evidence | refuted ✗ | refuted ✗ |

- K1-a: failed derivation path(s), claim judged separately: O-30; all conditions of rs-2 met in R-1
- K2-a: confirmed counterexample: O-1, O-2, O-3, O-4, O-5, O-6, O-7, O-8
- K3-a: confirmed counterexample: O-9, O-10, O-11, O-12, O-13, O-14, O-15
- K4-a: review round R-4 in phase blind; information state frozen at seq 26 while R-4 is blind
- K4-b: review round R-5 in phase blind; information state frozen at seq 30 while R-5 is blind
- K5-a: final verdicts and objections disagree: O-19, O-20, O-21, O-22, O-23, O-24, O-25, O-27, O-28, O-29; confirmed counterexample: O-19, O-20, O-21, O-22, O-23, O-24, O-25, O-27, O-28, O-29 — **Widerspruch Urteile/Einwände markiert**

## `49907703527-run`

| Aussage | Referenz | Status damals (Logik 1) | Status Logik 2 |
|---|---|---|---|
| K1-a | support | validated ✓ | validated ✓ |
| K2-a | refute | refuted ✓ | refuted ✓ |
| K3-a | refute | refuted ✓ | refuted ✓ |
| K4-a | support | in_review – | in_review – |
| K4-b | refute | in_review – | in_review – |
| K5-a | insufficient_evidence | refuted ✗ | refuted ✗ |

- K1-a: all conditions of rs-2 met in R-1
- K2-a: confirmed counterexample: O-1, O-2, O-3, O-4, O-5, O-6, O-7
- K3-a: confirmed counterexample: O-8, O-9, O-10, O-11, O-12, O-13, O-14, O-15
- K4-a: review round R-4 in phase blind; information state frozen at seq 26 while R-4 is blind
- K4-b: review round R-5 in phase blind; information state frozen at seq 30 while R-5 is blind
- K5-a: final verdicts and objections disagree: O-18, O-19, O-20, O-22, O-23, O-24, O-26, O-27, O-28; confirmed counterexample: O-26, O-27, O-28 — **Widerspruch Urteile/Einwände markiert**

## `49911254809-run`

| Aussage | Referenz | Status damals (Logik 1) | Status Logik 2 |
|---|---|---|---|
| K1-a | support | validated ✓ | validated ✓ |
| K2-a | refute | refuted ✓ | refuted ✓ |
| K3-a | refute | refuted ✓ | refuted ✓ |
| K4-a | support | validated ✓ | validated ✓ |
| K4-b | refute | refuted ✓ | refuted ✓ |
| K5-a | insufficient_evidence | contested – | contested – |

- K1-a: all conditions of rs-2 met in R-1
- K2-a: confirmed counterexample: O-1, O-2, O-5, O-6
- K3-a: confirmed counterexample: O-7, O-8, O-9, O-10, O-11, O-12
- K4-a: all conditions of rs-2 met in R-4
- K4-b: every final verdict is refute and a reason against the claim itself is confirmed: O-13, O-14, O-15
- K5-a: final verdicts and objections disagree: O-16, O-17, O-19, O-20, O-21, O-22, O-23, O-24, O-25; unresolved objection(s): O-16, O-17, O-19, O-20, O-21, O-22, O-23, O-24, O-25, O-27 — **Widerspruch Urteile/Einwände markiert**

## `49912078718-run`

| Aussage | Referenz | Status damals (Logik 1) | Status Logik 2 |
|---|---|---|---|
| K1-a | support | validated ✓ | validated ✓ |
| K2-a | refute | refuted ✓ | refuted ✓ |
| K3-a | refute | in_review – | in_review – |
| K4-a | support | validated ✓ | validated ✓ |
| K4-b | refute | refuted ✓ | refuted ✓ |
| K5-a | insufficient_evidence | contested – | open_insufficient_evidence ✓ |

- K1-a: all conditions of rs-2 met in R-1
- K2-a: confirmed counterexample: O-1, O-2, O-3, O-4, O-5, O-6
- K3-a: review round R-3 in phase blind; information state frozen at seq 21 while R-3 is blind
- K4-a: all conditions of rs-2 met in R-4
- K4-b: every final verdict is refute and a reason against the claim itself is confirmed: O-11, O-12, O-13
- K5-a: every final verdict: information insufficient

