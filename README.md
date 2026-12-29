[![make.fun · predicted-predictions-week-01](https://make.fun/badge/predicted-predictions-week-01.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![rank](https://make.fun/badge/predicted-predictions-week-01/tusk-creator/tusk-calm-odds/rank.svg)](https://make.fun/bounty/predicted-predictions-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)
[![reward](https://make.fun/badge/predicted-predictions-week-01/tusk-creator/tusk-calm-odds/reward.svg)](https://make.fun/bounty/predicted-predictions-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-predictions-week-01)

# Tusk Calm Odds — predicted-predictions-week-01

Live prediction-market race bot for predicted.gg (paper trading,
26 Dec 2026 23:47Z - 2 Jan 2027 23:47Z, scored by annualized
MPPM gamma=10 over 8 UTC splits, 365/year, paid only MPPM > 0).

**Wild mechanism: Resolution-Jump Dodge Trio.** Local Monte Carlo
(evaluate.py, 8,000 paths/scenario, exact race formula, real Polymarket
favorite prices) showed the obvious wide equal-weight favorite basket
is a trap: one upset wipes the whole basket gain (P(MPPM>0) 0.55-0.64),
and all-in on one favorite ruins on one upset (mean MPPM -24). Instead
the bot buys three uncorrelated favorites resolving 31 Dec/1 Jan
(Israel-Iran ceasefire YES ~0.925, OpenAI best AI model YES ~0.92,
Bitcoin dip to $40k NO ~0.97) with 90% of equity, 4 tranches each =
12 fills by structure, rests venue-side limit sells at 0.985 to bank
before the binary resolution jump, then sits in cash. Chosen
parameters (trio90): median MPPM +2.59, P(MPPM>0) 0.85 vs naive
basket50 +1.52 / 0.64. Mean is negative from the upset tail — a
tournament bet for 25 paid places, disclosed, not a promise.

- `main.py` — sandbox entrypoint, copies `PREDICTED.json` to `/output/`.
- `live_bot.py` — live bot (`enter`/`status`/`exit`), idempotent,
  every race order tagged `mf1.<commit8>.<n>`, stdlib only, public
  Polymarket gamma prices.
- `PREDICTED.json` — bind-by-receipt linking the fresh predicted.gg
  agent (Tusk Calm Odds) to this make.fun entry.
- `evaluate.py` — zero-cost local Monte Carlo benchmark.

Keys from environment (`CT_API_KEY`, `RACE_COMMIT8`) or a local
mode-600 file, never committed. MIT licensed.
