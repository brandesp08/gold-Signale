# Gold-Signal

Zeigt alle 5 Minuten Buy = Long, Sell = Short oder Abwarten für Gold, mit Wahrscheinlichkeit für die nächsten 15 Minuten. Dazu ein TradingView-Chart mit RSI und MACD.

- `index.html`: Website, läuft komplett im Browser (auch auf dem iPhone), mit Kalender für US-Termine und Signal-Protokoll
- `melder.mjs`: schickt Ein- und Ausstiege der Strategie Trend-Ausbruch über ntfy aufs Handy (GitHub Actions, Secret `NTFY_KANAL`)
- `gold.py`: ältere 1-Stunden-Version als Python-Programm, Start mit `python gold.py`

Kurse: PAXG/USDT von Binance. Im Test 2026 lagen Long-Signale in 54,0 % der Fälle richtig, vor Spread und Gebühren. Keine Anlageberatung.
