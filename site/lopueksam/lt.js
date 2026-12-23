/* Lõpueksami trenn: lapse kood, tehtud töö loendur ja edetabel (Firebase Firestore REST, ilma SDK-ta).
   Kood tuleb aadressist (?k=JK) või viimati kasutatud koodist. Ilma koodita töötab trenn nagu enne ja midagi ei saadeta.
   Saadetakse ainult: kood, aine, tehtud ülesannete arv päevade kaupa, selgeks saadud teemade arv, XP. */
(function () {
  // Firebase'i projekt (veebivõti ei ole salajane, kirjutamist piiravad Firestore'i reeglid, vt LOEMIND.md)
  const FB = {projectId: 'lopueksam', apiKey: 'AIzaSyDqfAJkVdTACVooO-M03p6ZFbH_mjKWmMA'};
  const ON = !!(FB.projectId && FB.apiKey);
  const URL_DOCS = ON ? `https://firestore.googleapis.com/v1/projects/${FB.projectId}/databases/(default)/documents/edetabel` : '';
  const CODE_RE = /^[A-Z]{2,3}$/;
  const AINED = {mat: 'Matemaatika', est: 'Eesti keel'};

  function code() {
    let k = '';
    try { k = (new URLSearchParams(location.search).get('k') || '').toUpperCase(); } catch (e) {}
    if (CODE_RE.test(k)) { try { localStorage.setItem('lopueksam-laps', k); } catch (e) {} return k; }
    try { k = localStorage.getItem('lopueksam-laps') || ''; } catch (e) { k = ''; }
    return CODE_RE.test(k) ? k : '';
  }
  const KID = code();
  const today = (d = new Date()) => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  const dayKey = n => { const d = new Date(); d.setDate(d.getDate() - n); return today(d); };

  // iga lapse edenemine eraldi (mitu last samas seadmes)
  const key = base => KID ? base + '-' + KID : base;

  let aine = null, stats = null, timer = null, C = null;
  const ckey = () => 'lt-' + KID + '-' + aine;
  function loadC() { try { C = JSON.parse(localStorage.getItem(ckey())); } catch (e) {} if (!C || !C.d) C = {d: {}, total: 0}; }
  const saveC = () => { try { localStorage.setItem(ckey(), JSON.stringify(C)); } catch (e) {} };

  function init(o) {
    aine = o.aine; stats = o.stats;
    loadC();
    if (!KID) return;
    const bar = document.createElement('div');
    bar.className = 'lt-bar';
    bar.innerHTML = `<a href="./${KID}/">‹ ${KID} · minu leht ja edetabel</a>`;
    bar.style.cssText = 'font:600 14px Inter,system-ui,sans-serif;padding:8px 16px;background:rgba(127,127,127,.12)';
    bar.firstChild.style.cssText = 'color:inherit;text-decoration:none';
    document.body.prepend(bar);
  }

  function answered() {
    if (!aine) return;
    const t = today();
    C.d[t] = (C.d[t] || 0) + 1; C.total++;
    const keep = Object.keys(C.d).sort().slice(-60); const d = {}; keep.forEach(k => d[k] = C.d[k]); C.d = d;
    saveC();
    if (!KID) return;
    clearTimeout(timer); timer = setTimeout(push, 2500);
  }

  /* päeva eesmärk: GOAL ülesannet päevas (mõlemad ained kokku); seeria = järjestikused päevad, kus eesmärk täideti */
  const GOAL = 10;
  const STRONG = ['JK', 'LK'];   // tugev tase: ring on 2 rasket ülesannet, päeva eesmärk üks ring
  const strong = kid => STRONG.includes(kid);
  const goalOf = kid => strong(kid) ? 2 : GOAL;
  function streakOf(sum, goal) { let s = 0, i = (sum[dayKey(0)] || 0) >= goal ? 0 : 1; while ((sum[dayKey(i)] || 0) >= goal) { s++; i++; } return s; }
  function day(kid = KID) {
    const sum = {};
    Object.keys(AINED).forEach(a => {
      let c = null;
      if (a === aine && C && kid === KID) c = C; else { try { c = JSON.parse(localStorage.getItem('lt-' + kid + '-' + a)); } catch (e) {} }
      if (c && c.d) Object.keys(c.d).forEach(d => sum[d] = (sum[d] || 0) + c.d[d]);
    });
    return {tana: sum[today()] || 0, goal: goalOf(kid), seeria: streakOf(sum, goalOf(kid))};
  }
  function goalHTML(kid) {
    const g = day(kid), done = g.tana >= g.goal, w = Math.min(100, Math.round(g.tana / g.goal * 100));
    return '<div class="lt-goal" style="margin:14px 0 4px;max-width:420px">' +
      '<div style="display:flex;justify-content:space-between;gap:12px;font-weight:600"><span>' + (done ? 'Päeva eesmärk täis!' : 'Päeva eesmärk') + '</span><span>' + Math.min(g.tana, g.goal) + '/' + g.goal + '</span></div>' +
      '<div style="height:12px;border-radius:6px;background:rgba(127,127,127,.3);overflow:hidden;margin-top:6px"><i style="display:block;height:100%;width:' + w + '%;background:#2fb36b;border-radius:6px"></i></div>' +
      '<div style="margin-top:6px;opacity:.85">' + (done ? (g.seeria > 1 ? 'Seeria: ' + g.seeria + ' päeva järjest 🔥' : 'Seeria algas! Tule homme tagasi 🔥') : 'Veel ' + (g.goal - g.tana) + ' ülesannet' + (g.seeria ? ', siis seeria tõuseb ' + (g.seeria + 1) + ' päevani 🔥' : ', siis algab seeria 🔥')) + '</div></div>';
  }

  const int = v => ({integerValue: String(Math.max(0, Math.round(v || 0)))});
  function push() {
    if (!ON || !KID || !aine) return;
    const s = stats ? stats() : {};
    const days = {}; Object.keys(C.d).forEach(k => days[k] = int(C.d[k]));
    const body = {fields: {
      kid: {stringValue: KID}, aine: {stringValue: aine}, kokku: int(C.total),
      paevad: {mapValue: {fields: days}}, selge: int(s.selge), teemad: int(s.teemad), xp: int(s.xp),
      uuendatud: {timestampValue: new Date().toISOString()}
    }};
    fetch(`${URL_DOCS}/${KID}_${aine}?key=${FB.apiKey}`, {method: 'PATCH', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), keepalive: true}).catch(() => {});
  }
  addEventListener('pagehide', () => { if (timer) { clearTimeout(timer); timer = null; push(); } });

  /* edetabel: kokkuvõte lapse kaupa */
  function summarize(docs) {
    const kids = {};
    const week = new Set([0, 1, 2, 3, 4, 5, 6].map(dayKey));
    docs.forEach(doc => {
      const f = doc.fields || {}, kid = f.kid && f.kid.stringValue, a = f.aine && f.aine.stringValue;
      if (!kid || !CODE_RE.test(kid) || !AINED[a]) return;
      const k = kids[kid] || (kids[kid] = {kid, nadal: 0, kokku: 0, sum: {}, ained: {}});
      const pd = (f.paevad && f.paevad.mapValue && f.paevad.mapValue.fields) || {};
      let w = 0;
      Object.keys(pd).forEach(d => { const n = +pd[d].integerValue || 0; k.sum[d] = (k.sum[d] || 0) + n; if (week.has(d)) w += n; });
      const tot = +(f.kokku && f.kokku.integerValue) || 0;
      k.nadal += w; k.kokku += tot;
      k.ained[a] = {nadal: w, selge: +(f.selge && f.selge.integerValue) || 0, teemad: +(f.teemad && f.teemad.integerValue) || 0};
    });
    return Object.values(kids).map(k => {
      k.seeria = streakOf(k.sum, goalOf(k.kid));   // täna või eile lõppenud päevad, kus eesmärk täideti
      k.paevi = [0, 1, 2, 3, 4, 5, 6].filter(n => (k.sum[dayKey(n)] || 0) > 0).length;
      return k;
    }).sort((a, b) => b.nadal - a.nadal || b.seeria - a.seeria || b.kokku - a.kokku || a.kid.localeCompare(b.kid));
  }

  async function board(el, me) {
    if (!ON) { el.innerHTML = '<p class="lt-note">Edetabel ei ole veel sisse lülitatud. Trenn töötab ka ilma selleta.</p>'; return; }
    el.innerHTML = '<p class="lt-note">Laen edetabelit …</p>';
    try {
      let docs = [], tok = '';
      do {
        const r = await fetch(`${URL_DOCS}?key=${FB.apiKey}&pageSize=100${tok ? '&pageToken=' + encodeURIComponent(tok) : ''}`);
        if (!r.ok) throw new Error(r.status);
        const j = await r.json(); docs = docs.concat(j.documents || []); tok = j.nextPageToken || '';
      } while (tok);
      const rows = summarize(docs);
      if (!rows.length) { el.innerHTML = '<p class="lt-note">Keegi pole veel trenni teinud. Ole esimene!</p>'; return; }
      const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
      const sel = a => a ? `${a.selge}/${a.teemad}` : '–';
      el.innerHTML = `<table class="lt-t"><thead><tr><th>#</th><th>Kood</th><th title="Viimase 7 päeva jooksul tehtud ülesanded">7 päeva</th><th title="Mitu päeva järjest täideti päeva eesmärk (10 ülesannet)">Seeria</th><th title="Selgeks saadud teemad matemaatikas">Mat. selge</th><th title="Selgeks saadud teemad eesti keeles">Eesti selge</th><th>Kokku</th></tr></thead><tbody>` +
        rows.map((k, i) => `<tr${k.kid === me ? ' class="me"' : ''}><td>${i + 1}</td><td><b>${esc(k.kid)}</b></td><td>${k.nadal}</td><td>${k.seeria ? k.seeria + ' 🔥' : '0'}</td><td>${sel(k.ained.mat)}</td><td>${sel(k.ained.est)}</td><td>${k.kokku}</td></tr>`).join('') +
        '</tbody></table>';
    } catch (e) {
      el.innerHTML = '<p class="lt-note">Edetabelit ei õnnestunud laadida. Proovi hiljem uuesti.</p>';
    }
  }

  window.LT = {kid: KID, key, init, answered, board, summarize, day, goalHTML, goal: goalOf(KID), strong, on: ON};
})();
