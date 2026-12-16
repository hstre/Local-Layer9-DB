# Local Layer-9 DB

Eine lokale Layer-9-Datenbank für die Forschungsarbeit mit LLMs. Alle Claims liegen hier mit
Annahmen, Links, Quellen, Konflikten und vollständiger Herkunft. So überleben sie den Wechsel
zwischen Chats und Modellen, und die Literaturarbeit läuft parallel statt am Schluss.

Grundlagen: *Layer 9 — The Missing Top Layer of the Internet* (SSRN 6694758),
Alexandria Protocol v2.2, MIVP 2.1. Der Entwurf steht in [`ARCHITECTURE.md`](ARCHITECTURE.md).

## Stand

**Phase 1 (Kern) ist fertig**: Journal, Identität, Prüfregeln, EPC-Grenze, Lese-Abfragen, Tests.
Die Arbeits-CLI mit Kontextpaket und Intake (Phase 2) und der MCP-Server (Phase 3) fehlen noch.

## Prinzip

- `data/journal/ops.jsonl` ist die **Quelle der Wahrheit**: append-only und hash-verkettet. Es
  liegt in Git.
- `data/.cache/layer9.sqlite` ist nur ein Cache und wird bei Bedarf aus dem Journal neu gebaut.
- Geschrieben wird nur über Operationen (`Layer9.submit`). LLM-vermittelte Operationen landen
  als `proposed`. Annehmen, validieren, versiegeln und verwerfen kann nur ein Mensch.
- Die DB stellt keine Wahrheit fest. `validated`/`sealed` sind Prüfstatus, keine
  Wahrheitswerte.

## Benutzung (Python, Phase 1)

```python
from layer9db import Layer9, query

db = Layer9("data")
me = db.submit("register_identity", {"kind": "human", "label": "hstre"}, actor=None).handle
claude = db.submit("register_identity", {"kind": "llm", "label": "claude @ claude.ai",
                   "model_family": "anthropic-claude", "declared_model": "claude-opus-5-5"},
                   actor=me).handle

a = db.submit("create", {"type": "assumption", "statement": "…"}, actor=me).handle
c = db.submit("claim", {"statement": "…", "category": "MODEL", "modality": "hypothesis",
                        "assumptions": [a]}, actor=me).handle
query.get(db.conn, c)          # ClaimNode mit lit_status, Support-Zählung, Provenienz
query.open_items(db.conn)      # Vorschläge, Konflikte, Branches, Einwände, Literaturlücken
```

CLI (vorläufig): `l9 verify | rebuild | get C-1 | search "…" | open`.

## Entwicklung

```bash
make install   # pip install -e ".[dev]"
make test      # pytest
make lint      # ruff
```
