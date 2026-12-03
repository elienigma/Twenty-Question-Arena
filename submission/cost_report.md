# Twenty Questions: cost and speed report

Model: gpt-6-luna. Games played: 20 (20 won). Each game is a fixed script: 18 questions, 1 hint and a final correct guess (20 moves).

## Latency (seconds)

| What | Average | Median | 95th percentile | Slowest |
|---|---|---|---|---|
| Game (20 moves) | 26.95 | 22.92 | 43.80 | 67.81 |
| Model move | 1.42 | 1.14 | 2.55 | 9.40 |
| Model call | 1.41 | 1.13 | 2.54 | 9.39 |

## Tokens and calls (average per game)

- Model calls: 19.0
- Input tokens: 1782
- Output tokens: 1047
- Extra attempts across model moves (all games): 0

- Failed model calls: 0

## Estimated cost (USD)

Prices used: $0.1 per million input tokens, $0.5 per million output tokens.

| What | Average | Median | 95th percentile | Most expensive |
|---|---|---|---|---|
| One game | $0.00070 | $0.00068 | $0.00079 | $0.00082 |

Total for 20 games: $0.01404
