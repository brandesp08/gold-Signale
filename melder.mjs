// Schickt neue Long- und Short-Signale über ntfy aufs Handy. Läuft in GitHub Actions.
// Der Name des Kanals steht im Repository-Secret NTFY_KANAL, nie in dieser öffentlichen Datei.
import { readFileSync } from 'node:fs';

const kanal = (process.env.NTFY_KANAL || '').trim(), test = process.env.TEST === 'true';
const NTFY = process.env.NTFY_URL || 'https://ntfy.sh', PAUSE = 3600;   // gleiche Richtung höchstens einmal pro Stunde
const SEITE = 'https://brandesp08.github.io/gold-Signale/';

// Dieselbe Rechnung wie auf der Website
const html = readFileSync(new URL('index.html', import.meta.url), 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const { analyse, marktZu, URL_KURSE, KERZE } = new Function(js + ';return { analyse, marktZu, URL_KURSE, KERZE }')();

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
    await sende({ title: 'Gold-Signal: Test', message: 'Es klappt! Hier kommen ab jetzt deine Long- und Short-Signale.' });
    return 'Testnachricht gesendet';
  }
  if (marktZu(Date.now())) return 'Markt geschlossen';
  const roh = await (await hole(URL_KURSE)).json(), fertig = roh.filter(k => k[6] < Date.now());
  const ende = fertig.at(-1)[0] / 1000 + KERZE;
  if (fertig.length < 300 || Date.now() / 1000 - ende > 600) return 'Kurse veraltet';
  const a = analyse(fertig.map(k => +k[4]));
  if (a.signal === 'Abwarten') return 'Abwarten';
  const titel = a.signal === 'Long' ? 'Buy = Long' : 'Sell = Short';
  const alt = (await (await hole(`${NTFY}/${encodeURIComponent(kanal)}/json?poll=1&since=2h`)).text())
    .split('\n').filter(Boolean).map(z => JSON.parse(z)).filter(m => m.event === 'message');
  if (alt.some(m => m.title?.startsWith(titel) && m.time > Date.now() / 1000 - PAUSE)) return titel + ' schon gemeldet';
  const z = (x, n) => x.toLocaleString('de-DE', { minimumFractionDigits: n, maximumFractionDigits: n });
  const uhr = new Date(ende * 1000).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Berlin' });
  await sende({
    title: `${titel} (${z(a.signal === 'Long' ? a.steigen : 100 - a.steigen, 1)} %)`, tags: [a.signal === 'Long' ? 'green_circle' : 'red_circle'],
    message: `Gold ${z(+fertig.at(-1)[4], 2)} $ (PAXG), Signal von ${uhr} Uhr für die nächsten 15 Minuten. Schwaches Signal, nur mit Stop-Loss. Keine Anlageberatung.`,
  });
  return titel + ' gesendet';
}

if (!kanal) {
  console.log('::notice::Secret NTFY_KANAL fehlt noch, es wird nichts gesendet.');
  process.exitCode = test ? 1 : 0;
} else {
  try { console.log(await pruefe()); }
  catch (fehler) {   // normale Läufe nicht rot machen, sonst schickt GitHub alle 5 Minuten eine E-Mail
    console.log('::warning::' + fehler.message);
    process.exitCode = test ? 1 : 0;
  }
}
