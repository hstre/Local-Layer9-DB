# Diagnose K4 (49911046517)

Je Aufruf: Abbruchgrund, Tokens, Kosten, ob die Antwort als Erstbeitrag verwertbar war. Nichts wird journalisiert.

| Modell / Variante | Abbruchgrund | Tokens ein/aus | verwertbar |
|---|---|---|---|
| `openai/gpt-6-luna` / A unverändert | stop | 920/939 | ja |
| `google/gemini-3.5-flash-lite` / A unverändert | stop | 976/675 | ja |
| `google/gemini-3.5-flash-lite` / B Unterlagen als Zitat | stop | 995/587 | ja |
| `google/gemini-3.5-flash-lite` / C ohne JSON-Modus | stop | 976/548 | ja |
| `google/gemini-3.5-flash-lite` / E nummerierte Schritte | stop | 1,004/684 | ja |
| `google/gemini-3.5-flash-lite` / F indirekte Rede | stop | 980/599 | ja |
| `google/gemini-3.5-flash-lite` / D ohne Unterlagen | stop | 630/480 | ja |
| `deepseek/deepseek-v4.1-flash` / A unverändert | stop | 1,010/2,666 | ja |

Kosten: $0.0125 von höchstens $0.10.
