# Local Layer-9 DB

Eine lokale Layer-9-Datenbank für die Forschungsarbeit mit LLMs. Alle Claims liegen hier mit
Annahmen, Links, Quellen, Konflikten und vollständiger Herkunft. So überleben sie den Wechsel
zwischen Chats und Modellen, und die Literaturarbeit läuft parallel statt am Schluss.

Grundlagen: *Layer 9 — The Missing Top Layer of the Internet* (SSRN 6694758),
Alexandria Protocol v2.2, MIVP 2.1. Der Entwurf steht in [`ARCHITECTURE.md`](ARCHITECTURE.md).

## Entscheidung vom 16. Dezember 2026 – Vertrauensmodus für den Pilotversuch

**Verbessert die gegenseitige Kritik die Ergebnisse gegenüber den unabhängigen Ersturteilen der einzelnen Modelle?**

Wir gehen für diesen Versuch von kooperativen, fehlbaren Teilnehmern aus. Jedes Modell
erhält dasselbe Prüfungspaket in einem eigenen Kontext. Erst wenn alle Erstgutachten
vorliegen, werden die Begründungen offengelegt. Danach prüfen die Beteiligten die Argumente
der anderen im Anti-Delphi-Verfahren und begründen ihr abschließendes Urteil.

Wir vergleichen Erst- und Endurteile mit vorab festgelegten Referenzlösungen.
Auch neu entstandene Fehler, ungelöste Einwände und ausbleibende Verbesserungen zählen
zum Ergebnis. Einigkeit allein belegt keine Richtigkeit.

**Grenzen des Versuchs.** Modellidentitäten und Unabhängigkeit gelten als deklariert
(`declared`). Die Verblindung erfolgt organisatorisch. Die Zahl der angeforderten
Modellfamilien belegt nicht, welche Modelle tatsächlich geantwortet haben (F-9).
Automatisch im Namen von `operator` protokollierte Schritte gelten nicht als persönliche
Entscheidung oder fachliche Prüfung durch einen Menschen (F-10).

Die vollständige MIVP-Prüfung und die kryptografische Absicherung stellen wir bis
zur Auswertung des Piloten zurück. Commit-Reveal bleibt optional.

## Stand

**Phase 1 (Kern) ist fertig**: Journal, Identität, Prüfregeln, EPC-Grenze, Lese-Abfragen, Tests.
**ADR-0001 (epistemische Governance) ist umgesetzt**: Blindgutachten, Anti-Delphi-Phase,
Modellfamilien und Herleitungslinien, Prüfmerkmale als Bitmaske, abgeleiteter Status,
Quellen/Extraktion/Errata, Lösungsversuche, Kennzahlen. Getestet mit synthetischen Daten
([`docs/ADR-0001-review-governance.md`](docs/ADR-0001-review-governance.md)).
**ADR-0002 (Korrekturen nach unabhängigem Review von `e9d856c`)**: Begründungspflicht und
Nachweisstufen (behauptet < dokumentiert < verifiziert < reproduziert), zentrale Zugriffsregel
für die Blindphase mit verbindlicher Rundenkonfiguration, zweistufige Claim-Identität
([`docs/ADR-0002-review-corrections.md`](docs/ADR-0002-review-corrections.md),
Befunde in [`docs/findings/`](docs/findings/README.md)).
**ADR-0003 (zweite Korrekturrunde, Review von `8cb1416`)**: Claim-Identität mit
Groß-/Kleinschreibung, Symbolen und Klammern (`l9-claim-2`; Ähnlichkeit nur als Hinweis),
eingefrorener Informationsstand jeder Blindrunde mit Sperrfrist für spätere Beiträge, Grundsatz
der offenen Forschungsinitiative
([`docs/ADR-0003-identity-blinding-open-initiative.md`](docs/ADR-0003-identity-blinding-open-initiative.md)).
**ADR-0004 (Entwurf, teilweise umgesetzt)**: autonomer Forschungsbetrieb. Umgesetzt sind die
journalbasierte Aufgabenverwaltung (`l9 task list|show`, `l9 op …`) und ein manuell zu
startender OpenRouter-Rauchtest. Agentenschnittstellen und weitere GitHub Actions sind noch
Entwurf
([`docs/ADR-0004-autonomous-research-operation.md`](docs/ADR-0004-autonomous-research-operation.md)).
**ADR-0005 (Review von `b23604d`, Variante A)**: keine Selbstbegutachtung auf irgendeinem Weg
(F-6), Ergebnisse an das Aufgabenziel gebunden (F-7), gesperrte Aufgaben auch einzeln unsichtbar
(F-8), versiegelte Runden mit Commit-Reveal (HPKE, `commit_review` / `disclose_round`),
automatische reguläre Phasenübergänge (`l9 auto status|step`, Workflow `l9-automation.yml`,
standardmäßig aus) und ein synthetischer Gesamtlauf ohne API-Kosten
(`python tools/synthetic_run.py`;
[`docs/ADR-0005-commit-reveal-automation.md`](docs/ADR-0005-commit-reveal-automation.md)).
**ADR-0006 (erster autonomer Forschungsdurchlauf)**: unverschlüsselter Betriebsmodus
(Commit-Reveal optional, Blindheit organisatorisch, Unabhängigkeit `declared`), Phasen A–E mit
drei Modellfamilien über OpenRouter, harter Budgetwächter, fünf kontrollierte Fälle mit
getrennten Referenzen, Workflow `l9-research.yml` (`estimate` / `simulate` / `run`). Simuliert
getestet; der erste bezahlte Lauf wartet auf Freigabe
([`docs/ADR-0006-autonomous-research-run.md`](docs/ADR-0006-autonomous-research-run.md)).
Es fehlen noch: Arbeits-CLI mit Kontextpaket und Intake (Phase 2), die signierte GitHub Action
für Variante A, MCP-Server (Phase 3).

## Prinzip

- `data/journal/ops.jsonl` ist die **Quelle der Wahrheit**: append-only und hash-verkettet. Es
  liegt in Git.
- `data/.cache/layer9.sqlite` ist nur ein Cache und wird bei Bedarf aus dem Journal neu gebaut.
- Geschrieben wird nur über Operationen (`Layer9.submit`). LLM-vermittelte Inhalte landen als
  `proposed`. Annehmen, verwerfen, Prüfrunden verwalten und freigeben kann nur ein Mensch.
- Der epistemische Status wird **abgeleitet**, nie gesetzt: aus Gutachten (Mensch oder LLM),
  Einwänden, Belegen und Regelwerk. `validated` heißt „Verfahren nach Regelwerk bestanden“,
  nicht „wahr“. Eine Freigabe ist nie eine Prüfung.

## Benutzung (Python, Phase 1)

```python
from layer9db import Layer9, query

db = Layer9("data")
me = db.submit("register_identity", {"kind": "human", "label": "hstre"}, actor=None).handle
claude = db.submit("register_identity", {"kind": "llm", "label": "claude @ claude.ai",
                   "model_family": "anthropic", "declared_model": "claude-opus-5-5"},
                   actor=me).handle

a = db.submit("create", {"type": "assumption", "statement": "…"}, actor=me).handle
c = db.submit("claim", {"statement": "…", "category": "MODEL", "modality": "hypothesis",
                        "assumptions": [a]}, actor=me).handle
query.get(db.conn, c)          # ClaimNode mit lit_status, Support-Zählung, Provenienz
query.open_items(db.conn)      # Vorschläge, Konflikte, Runden, Einwände, Literaturlücken

# Begutachtung (ADR-0001): Runde öffnen, Blindgutachten, Offenlegung, Revision, Abschluss
r = db.submit("open_review", {"target": c, "reviewers": ["I-2", "I-3"]}, actor=me).handle
# … submit_review je Gutachter (LLM über via=[I-n]), advance_review → anti_delphi → closed
```

CLI (vorläufig): `l9 verify | rebuild | get C-1 | search "…" | open | metrics` und
`l9 view blind R-1 | antidelphi R-1 --reader I-2 | objections [C-1] | deps C-1 | report C-1`
(Markdown für die iPad-Ansicht).

## Entwicklung

```bash
make install   # pip install -e ".[dev]"
make test      # pytest
make lint      # ruff
python tools/synthetic_run.py   # synthetischer Gesamtlauf, ohne API
```
