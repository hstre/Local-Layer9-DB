# Diagnose K4 (49910384326)

Je Aufruf: Abbruchgrund, Tokens, Kosten, ob die Antwort als Erstbeitrag verwertbar war. Nichts wird journalisiert.

| Modell / Variante | Abbruchgrund | Tokens ein/aus | verwertbar |
|---|---|---|---|
| `openai/gpt-6-luna` / A unverändert | stop | 920/934 | ja |
| `anthropic/claude-haiku-5.5` / A unverändert | content_filter | 1,569/323 | nein: anthropic/claude-haiku-5.5: empty answer (finish_reason content_filter) |
| `anthropic/claude-haiku-5.5` / B Unterlagen als Zitat | content_filter | 1,601/0 | nein: anthropic/claude-haiku-5.5: empty answer (finish_reason content_filter) |
| `anthropic/claude-haiku-5.5` / C ohne JSON-Modus | content_filter | 1,569/57 | nein: anthropic/claude-haiku-5.5: empty answer (finish_reason content_filter) |
| `anthropic/claude-haiku-5.5` / D ohne Unterlagen | stop | 1,076/1,847 | ja |
| `deepseek/deepseek-v4.1-flash` / A unverändert | stop | 1,032/2,421 | ja |

Kosten: $0.0029 von höchstens $0.10.
