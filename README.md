# Gold-Signal

Zeigt alle 15 Minuten Kaufen oder Verkaufen für Gold, dazu ein seltenes großes Signal mit Stop-Loss und Gewinnziel.

- `index.html`: Website, läuft komplett im Browser (auch auf dem iPhone), mit Kalender für US-Termine und Signal-Protokoll
- `melder.mjs`: schickt das 15-Minuten-Signal und das Große Signal über ntfy aufs Handy (GitHub Actions, Secret `NTFY_KANAL`)
- `gold.py`: ältere 1-Stunden-Version als Python-Programm, Start mit `python gold.py`

Kurse: PAXG/USDT von Binance. Im Test 2026 lag das 15-Minuten-Signal in 51 % der Fälle richtig, vor Spread und Gebühren. Keine Anlageberatung.
