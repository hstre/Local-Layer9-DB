# Diagnose K4 (49910725976)

Je Aufruf: Abbruchgrund, Tokens, Kosten, ob die Antwort als Erstbeitrag verwertbar war. Nichts wird journalisiert.

| Modell / Variante | Abbruchgrund | Tokens ein/aus | verwertbar |
|---|---|---|---|
| `openai/gpt-6-luna` / A unverändert | stop | 920/994 | ja |
| `anthropic/claude-haiku-5.5` / A unverändert | content_filter | 1,569/148 | nein: anthropic/claude-haiku-5.5: empty answer (finish_reason content_filter) |
| `anthropic/claude-haiku-5.5` / B Unterlagen als Zitat | content_filter | 1,601/562 | nein: anthropic/claude-haiku-5.5: empty answer (finish_reason content_filter) |
| `anthropic/claude-haiku-5.5` / C ohne JSON-Modus | content_filter | 1,569/284 | nein: anthropic/claude-haiku-5.5: empty answer (finish_reason content_filter) |
| `anthropic/claude-haiku-5.5` / E nummerierte Schritte | content_filter | 1,614/0 | nein: anthropic/claude-haiku-5.5: empty answer (finish_reason content_filter) |
| `anthropic/claude-haiku-5.5` / F indirekte Rede | content_filter | 1,575/0 | nein: anthropic/claude-haiku-5.5: empty answer (finish_reason content_filter) |
| `anthropic/claude-haiku-5.5` / D ohne Unterlagen | stop | 1,076/954 | ja |
| `deepseek/deepseek-v4.1-flash` / A unverändert | stop | 1,010/2,956 | ja |

Kosten: $0.0040 von höchstens $0.10.
