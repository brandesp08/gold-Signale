// Schickt das 15-Minuten-Signal und das Große Signal von der Website über ntfy aufs Handy. Läuft in GitHub Actions.
// Der Name des Kanals steht im Repository-Secret NTFY_KANAL, nie in dieser öffentlichen Datei.
import { readFileSync } from 'node:fs';

const kanal = (process.env.NTFY_KANAL || '').trim(), test = process.env.TEST === 'true';
const NTFY = process.env.NTFY_URL || 'https://ntfy.sh', FRISCH = 3 * 3600e3;   // ältere Ereignisse nicht mehr melden
const FRISCH15 = 10 * 60e3;   // 15-Minuten-Signal nur in den ersten 10 Minuten schicken
const SEITE = 'https://brandesp08.github.io/gold-Signale/';

// Dieselbe Rechnung wie auf der Website
const html = readFileSync(new URL('index.html', import.meta.url), 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const { handel, holeStunden, signal15, marktZu, URL_KURSE } = new Function(js + ';return { handel, holeStunden, signal15, marktZu, URL_KURSE }')();

async function hole(url, optionen = {}) {
  for (let i = 1; ; i++) {
    try {
      const a = await fetch(url, { ...optionen, signal: AbortSignal.timeout(10000) });
      if (!a.ok) throw Error('HTTP ' + a.status);
      return a;
    } catch (fehler) {
      if (i === 3) throw fehler;
      await new Promise(r => setTimeout(r, 2000 * i));
    }
  }
}
const sende = inhalt => hole(NTFY, { method: 'POST', body: JSON.stringify({ topic: kanal, click: SEITE, ...inhalt }) });

async function pruefe() {
  if (test) {
    await sende({ title: 'Gold-Signal: Test', message: 'Es klappt! Hier kommen ab jetzt die Kauf- und Verkaufssignale für Gold.' });
    return 'Testnachricht gesendet';
  }
  const dreimal = async f => { for (let i = 1; ; i++) try { return await f(); } catch (fehler) { if (i === 3) throw fehler; await new Promise(r => setTimeout(r, 2000 * i)); } };
  const [roh, minuten] = await Promise.all([dreimal(holeStunden), hole(URL_KURSE).then(a => a.json())]);
  const { trades } = handel(roh.filter(k => k[6] < Date.now()));
  const z = (x, n) => x.toLocaleString('de-DE', { minimumFractionDigits: n, maximumFractionDigits: n });
  const zeit = ms => new Date(ms).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Berlin' });
  const name = s => s > 0 ? 'Kaufen (Long)' : 'Verkaufen (Short)', neu = [];
  for (const t of trades.slice(-3)) {
    if (Date.now() - t.start < FRISCH && !t.ende) neu.push({ title: `Großes Signal: ${name(t.s)}, ${zeit(t.start)}`, tags: [t.s > 0 ? 'green_circle' : 'red_circle'],
      message: `Einstieg etwa ${z(t.kurs, 1)} $ (PAXG). Gewinnziel ${z(t.ziel, 1)} $. Stop-Loss ${z(t.stop, 1)} $, das sind ${z(Math.abs(t.kurs - t.stop), 1)} $ Abstand. Im Test waren 79 % der Trades im Plus, Verluste aber doppelt so groß wie Gewinne. Keine Anlageberatung.` });
    if (t.ende && Date.now() - t.ende < FRISCH) neu.push({ title: `Großes Signal: Trade beendet, ${zeit(t.ende)}`, tags: ['checkered_flag'],
      message: `${name(t.s)} vom ${zeit(t.start)}: ${{ Ziel: 'Gewinnziel erreicht', Zeit: 'Haltedauer vorbei' }[t.wie] || 'Stop-Loss erreicht'}, Ergebnis ${z(100 * t.s * (t.raus / t.kurs - 1), 2)} % vor Spread.` });
  }
  const a = signal15(minuten.filter(k => k[6] < Date.now())), alter = Date.now() - a.t * 1000;
  if (alter < FRISCH15 && !marktZu(Date.now())) {
    const uhr = ms => new Date(ms).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Berlin' });
    const stunde = +new Date().toLocaleString('en-GB', { hour: '2-digit', hour12: false, timeZone: 'Europe/Berlin' }), kauf = a.signal === 'Long';
    neu.push({ title: `${kauf ? 'Kaufen' : 'Verkaufen'} (15 Min.), ${uhr(a.t * 1000)}`, tags: [kauf ? 'green_circle' : 'red_circle'], priority: stunde >= 22 || stunde < 7 ? 2 : 3,   // nachts lautlos
      message: `Kurs ${z(a.kurs, 1)} $ (PAXG). Stärke ${a.stufe}, im Test ${a.quote} % richtig. Gilt bis ${uhr(a.t * 1000 + 900e3)} Uhr. Nach Spread im Test Verlust, nur fürs Demokonto.` });
  }
  if (!neu.length) return 'Nichts Neues';
  const alt = (await (await hole(`${NTFY}/${encodeURIComponent(kanal)}/json?poll=1&since=5h`)).text())
    .split('\n').filter(Boolean).map(x => JSON.parse(x).title);
  const senden = neu.filter(m => !alt.includes(m.title));
  for (const m of senden) await sende(m);
  return senden.length ? senden.map(m => m.title).join(' | ') + ' gesendet' : 'Schon gemeldet';
}

if (!kanal) {
  console.log('::notice::Secret NTFY_KANAL fehlt noch, es wird nichts gesendet.');
  process.exitCode = test ? 1 : 0;
} else {
  try { console.log(await pruefe()); }
  catch (fehler) {   // normale Läufe nicht rot machen, sonst schickt GitHub ständig E-Mails
    console.log('::warning::' + fehler.message);
    process.exitCode = test ? 1 : 0;
  }
}
