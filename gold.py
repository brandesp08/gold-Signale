"""Gold-Signal fürs Daytrading: Kaufen, Verkaufen oder Abwarten für die nächste Stunde.

Start:   python gold.py    ->  http://localhost:8000   (Beenden mit Strg+C)
Braucht nur Python 3.9+, keine weiteren Pakete.

Kurse: PAXG/USDT von Binance (Token, mit echtem Gold gedeckt), 1-Stunden-Kerzen.
Chart: TradingView, XAU/USD.
"""
import json
import time
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8000
SCHWELLE = 53   # Signal erst ab dieser Wahrscheinlichkeit (in Prozent)
URL = "https://data-api.binance.vision/api/v3/klines?symbol=PAXGUSDT&interval=1h&limit=1000"

# Auszählung der Stundenkerzen 29.12.2025 bis 29.12.2026: {"Trend,RSI": [gestiegen, Fälle]}
TABELLE = json.loads('{"0,0": [247, 459], "0,1": [878, 1781], "1,2": [465, 922], "1,3": [55, 123], "0,2": [218, 451], "2,3": [703, 1497], "2,4": [205, 395], "2,2": [233, 469], "1,1": [36, 62]}')
BASIS = 0.4936   # Anteil steigender Stunden insgesamt
TREND = ["abwärts", "gemischt", "aufwärts"]
RSI = ["unter 30", "30 bis 45", "45 bis 55", "55 bis 70", "über 70"]
_cache = {"zeit": 0, "kerzen": None}


def lade():
    """Abgeschlossene Kerzen als (Startzeit, Schlusskurs); höchstens alle 20 s neu."""
    if time.time() - _cache["zeit"] > 20:
        with urllib.request.urlopen(URL, timeout=10) as antwort:
            roh = json.load(antwort)
        jetzt = time.time() * 1000
        _cache["kerzen"] = [(k[0] // 1000, float(k[4])) for k in roh if k[6] < jetzt]
        _cache["kurs"] = float(roh[-1][4])
        _cache["zeit"] = time.time()
    return _cache["kerzen"], _cache["kurs"]


def ema(werte, n):
    a, aus = 2 / (n + 1), [werte[0]]
    for x in werte[1:]:
        aus.append(aus[-1] + a * (x - aus[-1]))
    return aus


def markt_zu(t):
    """Goldmarkt geschlossen: Freitag 21 Uhr bis Sonntag 23 Uhr (UTC)."""
    d = datetime.fromtimestamp(t, timezone.utc)
    return d.weekday() == 5 or (d.weekday() == 4 and d.hour >= 21) or (d.weekday() == 6 and d.hour < 23)


def analyse(kerzen):
    c = [k[1] for k in kerzen]
    e9, e21, e50, e200 = (ema(c, n)[-1] for n in (9, 21, 50, 200))
    macd = [a - b for a, b in zip(ema(c, 12), ema(c, 26))]
    auf = ema([0] + [max(b - a, 0) for a, b in zip(c, c[1:])], 27)[-1]
    ab = ema([0] + [max(a - b, 0) for a, b in zip(c, c[1:])], 27)[-1]
    rsi = 100 * auf / ((auf + ab) or 1)
    regeln = [("Kurs", "EMA 21", c[-1] > e21), ("EMA 9", "EMA 21", e9 > e21), ("Kurs", "EMA 50", c[-1] > e50),
              ("Kurs", "EMA 200", c[-1] > e200), ("MACD", "Signallinie", macd[-1] > ema(macd, 9)[-1])]
    p = sum(r[2] for r in regeln)
    t = 0 if p <= 1 else 1 if p <= 3 else 2
    r = 0 if rsi < 30 else 1 if rsi < 45 else 2 if rsi <= 55 else 3 if rsi <= 70 else 4
    hoch, n = TABELLE.get(f"{t},{r}", [0, 0])
    steigen = 100 * (hoch + 100 * BASIS) / (n + 100)   # kleine Gruppen zur Mitte ziehen
    signal = "Kaufen" if steigen >= SCHWELLE else "Verkaufen" if 100 - steigen >= SCHWELLE else "Abwarten"
    return dict(signal=signal, steigen=steigen, trend=t, rsi=rsi, rsi_gruppe=r, n=n, regeln=regeln, c=c,
                ende=kerzen[-1][0] + 3600)


def komma(x, n=1):
    return f"{x:,.{n}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def uhr(t):
    return f'<time data-t="{t}">{datetime.fromtimestamp(t).strftime("%d.%m., %H:%M")}</time>'


def inhalt():
    """Der Teil der Seite, der sich jede Minute erneuert."""
    try:
        kerzen, kurs = lade()
        if len(kerzen) < 300 or time.time() - kerzen[-1][0] > 3 * 3600:
            raise ValueError("Kurse veraltet")
    except Exception as fehler:
        print("Keine Kurse:", fehler)
        return ('<header><h1>Keine Daten</h1><p>Die Goldkurse sind gerade nicht erreichbar, deshalb gibt es kein '
                'Signal. Die Seite versucht es jede Minute erneut.</p></header>')
    a = analyse(kerzen)
    zu = markt_zu(time.time())
    signal = "Markt geschlossen" if zu else a["signal"]
    st = komma(a["steigen"])
    fa = komma(100 - round(a["steigen"], 1))
    grund = {"Kaufen": "Schwaches Signal: Im Test 2026 lagen Kaufsignale nur in 52,1 % der Fälle richtig.",
             "Verkaufen": "Schwaches Signal: Im Test 2026 lagen Verkaufssignale nur in 50,5 % der Fälle richtig.",
             "Abwarten": f"Keine Richtung erreicht {SCHWELLE} %.",
             "Markt geschlossen": "Am Wochenende gibt es kein Signal."}[signal]
    c = a["c"][-72:]
    lo, hi = min(c), max(c)
    linie = " ".join(f"{1000*i/71:.1f},{230-220*(v-lo)/((hi-lo) or 1):.1f}" for i, v in enumerate(c))
    regeln = "".join(f'<li><span>{x} über {y}</span><b class="{"ja" if ok else "nein"}">{"Ja" if ok else "Nein"}</b></li>'
                     for x, y, ok in a["regeln"])
    return f"""<header class="{signal.split()[0].lower()}">
<p class="top"><span>Gold, nächste Stunde</span><span>{komma(kurs, 2)} $ (PAXG)</span></p>
<h1>{signal}</h1><p>{grund} Berechnet mit der Stundenkerze bis {uhr(a['ende'])} Uhr.</p>
<div class="duo"><p><strong>{st} %</strong>steigt</p><p><strong>{fa} %</strong>fällt</p></div>
<div class="split"><i style="width:{a['steigen']:.1f}%"></i></div></header>
<section class="two"><div><h2>Trend: {TREND[a['trend']]}</h2><ul>{regeln}<li><span>RSI (14)</span><b>{komma(a['rsi'])}</b></li></ul></div>
<div><h2>Letzte 72 Stunden</h2><svg viewBox="0 0 1000 240" preserveAspectRatio="none" role="img" aria-label="Kursverlauf der letzten 72 Stunden"><polyline points="{linie}"/></svg>
<p class="top"><span>Tief {komma(lo, 0)} $</span><span>Hoch {komma(hi, 0)} $</span></p>
<p>Gezählt: {a['n']} frühere Stunden mit Trend „{TREND[a['trend']]}“ und RSI {RSI[a['rsi_gruppe']]}.</p></div></section>"""


def widget(name, **opt):
    opt.update(symbol="OANDA:XAUUSD", locale="de_DE", colorTheme="light", theme="light", width="100%")
    opt.setdefault("height", 520)
    return ('<div class="tradingview-widget-container"><div class="tradingview-widget-container__widget"></div>'
            f'<script src="https://s3.tradingview.com/external-embedding/embed-widget-{name}.js" async>'
            f'{json.dumps(opt)}</script></div>')


def seite():
    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><title>Gold-Signal 1 Stunde</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:#fff;color:#101418;font:16px/1.55 Manrope,system-ui,sans-serif;color-scheme:light}}
header,section,footer{{padding:32px max(16px,calc(50vw - 540px))}}
header{{background:#ffd84a}}.kaufen{{background:#8fd9a8}}.verkaufen{{background:#ff9d8f}}.markt{{background:#d8d8d4}}
h1{{font-size:clamp(44px,11vw,92px);line-height:1;margin:8px 0 16px;letter-spacing:-.03em}}
h2{{font-size:26px;line-height:1.15;margin:0 0 12px}}p{{margin:0 0 12px;max-width:68ch}}
.top,.duo{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 24px;max-width:none}}
.duo p{{margin:8px 0}}.duo p+p{{text-align:right}}.duo strong{{display:block;font-size:clamp(36px,9vw,60px);line-height:1.1}}
.split{{height:20px;background:#fff}}.split i{{display:block;height:100%;background:#101418}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:40px}}
ul{{list-style:none;margin:0;padding:0}}li{{display:flex;justify-content:space-between;gap:16px;padding:10px 0;border-bottom:1px solid #d8d8d4}}
.nein{{color:#b3261e}}.ja{{color:#1b6b3a}}svg{{display:block;width:100%;height:220px;margin-bottom:12px}}polyline{{fill:none;stroke:#101418;stroke-width:2.5;vector-effect:non-scaling-stroke}}
.tv{{display:grid;grid-template-columns:2fr 1fr;gap:24px}}.tv>div{{min-height:520px}}@media(max-width:800px){{.tv{{grid-template-columns:minmax(0,1fr)}}}}
footer{{background:#101418;color:#fff}}
</style></head><body><main id="live">{inhalt()}</main>
<section><h2>TradingView live mit RSI und MACD</h2><p>Das Chart zeigt Stundenkerzen, darunter RSI und MACD. Die Kauf- und Verkaufsanzeige von TradingView rechnet anders als das Signal oben. Beide können sich widersprechen.</p>
<div class="tv">{widget("advanced-chart", interval="60", timezone="Europe/Berlin", studies=["STD;RSI", "STD;MACD"], height=760)}{widget("technical-analysis", interval="1h", showIntervalTabs=True)}</div></section>
<footer><h2>Im Test 2026 kaum besser als ein Münzwurf</h2>
<p>Kaufsignale lagen in 52,1 % von 1.346 Fällen richtig, Verkaufssignale in 50,5 % von 91 Fällen. Spread und Gebühren sind noch nicht abgezogen. Damit wäre ein Gewinn allein mit diesem Signal nicht zu erwarten.</p>
<p>Die Prozentwerte zählen, was zwischen 29.12.2025 und 29.12.2026 in ähnlichen Stunden geschah. Nachrichten und Zinsentscheide sind nicht enthalten. PAXG kann etwas vom XAU/USD-Kurs deines Brokers abweichen. Keine Anlageberatung.</p></footer>
<script>
const zeiten=()=>document.querySelectorAll('time').forEach(e=>e.textContent=new Date(e.dataset.t*1000).toLocaleString('de-DE',{{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}}));
const live=document.getElementById('live');zeiten();
setInterval(async()=>{{try{{const r=await fetch('/live');if(!r.ok)throw 0;live.innerHTML=await r.text();zeiten()}}
catch{{live.innerHTML='<header><h1>Keine Verbindung</h1><p>Läuft gold.py noch? Das letzte Signal wird nicht mehr angezeigt, weil es veraltet sein kann.</p></header>'}}}},60000);
</script></body></html>"""


class Server(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/live"):
            return self.send_error(404)
        html = (seite() if self.path == "/" else inhalt()).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(html)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    print(f"Gold-Signal läuft: http://localhost:{PORT}  (Beenden mit Strg+C)")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Server).serve_forever()
    except KeyboardInterrupt:
        pass
