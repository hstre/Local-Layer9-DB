# Kostenschätzung Forschungsdurchlauf

Budgetgrenze: $1.00 (harter Abbruch vor jedem Aufruf, der sie überschreiten könnte).

| Modell | Preis ein/aus je 1 Mio. Tokens | erwartet | schlimmstenfalls |
|---|---|---|---|
| `openai/gpt-6-luna` | $0.10 / $0.50 | $0.0147 | $0.1039 |
| `anthropic/claude-haiku-5.5` | $0.10 / $0.50 | $0.0147 | $0.1039 |
| `deepseek/deepseek-v4.1-flash` | $0.05 / $0.48 | $0.0117 | $0.0934 |

- Erwartet: **$0.041**
- Schlimmstenfalls: **$0.301** (jeder Aufruf schöpft max_tokens aus, zwei Anti-Delphi-Durchgänge, jeder Aufruf braucht eine Korrektur)
- Aufrufe ohne Korrekturen: höchstens 45
- Nicht eingerechnet: Wiederholungen nach technischen Fehlern (höchstens zwei je Aufruf). Die Budgetgrenze gilt auch für sie.

Preise: aktuelle Listenpreise von OpenRouter. Abgerechnet wird der von OpenRouter gemeldete tatsächliche Betrag.
