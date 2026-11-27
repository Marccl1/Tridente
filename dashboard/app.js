// TRIDENTE · Panel de control móvil (sin build: HTML + JS + Supabase)
const CFG = window.TRIDENTE || {};
const DEMO = !CFG.SUPABASE_URL || CFG.SUPABASE_URL.includes('TU-PROYECTO') || location.search.includes('demo=1');

const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const fmt = (n, d = 2) => (n == null ? '—' : Number(n).toLocaleString('es-ES', {maximumFractionDigits: d}));
const pct = (p) => (p == null ? '—' : `${Math.round(p * 100)}%`);
const toast = (m) => {
  const t = $('#toast');
  t.textContent = m;
  t.classList.remove('hidden');
  clearTimeout(t._h);
  t._h = setTimeout(() => t.classList.add('hidden'), 2600);
};
const copy = async (txt, label = 'Copiado') => {
  try {
    await navigator.clipboard.writeText(txt);
    toast(label);
  } catch {
    prompt('Copia el texto:', txt);
  }
};
const STATUS = {
  pending: ['En cola', ''], analyzing: ['Analizando', 'warn'], analyzed: ['Analizado', 'warn'], scripting: ['Guion', 'warn'],
  voicing: ['Voz', 'warn'], rendering: ['Renderizando', 'warn'], ready: ['Listo', 'ok'], approved: ['Aprobado', 'ok'],
  published: ['Publicado', 'ok'], skipped: ['Sin vídeo hoy', ''], failed: ['Error', 'err'],
};
const MARKETS = {
  shots: 'Remates', shots_on_target: 'Remates a puerta', saves: 'Paradas', fouls_committed: 'Faltas cometidas',
  fouls_drawn: 'Faltas recibidas', tackles: 'Entradas', cards: 'Tarjetas', goals: 'Goles', assists: 'Asistencias',
};

// ------------------------------------------------------------------ capa de datos
let sb = null;
let demoData = null;

async function initData() {
  if (DEMO) {
    demoData = await (await fetch('demo-data.json')).json();
    return;
  }
  const {createClient} = await import('https://esm.sh/@supabase/supabase-js@2');
  sb = createClient(CFG.SUPABASE_URL, CFG.SUPABASE_ANON_KEY);
}

const api = {
  async session() {
    if (DEMO) return {user: {email: 'demo@tridente'}};
    const {data} = await sb.auth.getSession();
    return data.session;
  },
  async login(email) {
    const {error} = await sb.auth.signInWithOtp({email, options: {emailRedirectTo: location.href.split('#')[0]}});
    if (error) throw error;
  },
  async runs(limit = 30) {
    if (DEMO) return demoData.runs;
    const {data, error} = await sb.from('runs').select('id,run_date,status,stage_detail,version,picks,script,caption,hashtags,video_path,cover_path,duration_s,error,updated_at,analysis,needs_lineup_check').order('created_at', {ascending: false}).limit(limit);
    if (error) throw error;
    return data;
  },
  async updateRun(id, values) {
    if (DEMO) return Object.assign(demoData.runs.find((r) => r.id === id), values);
    const {error} = await sb.from('runs').update({...values, updated_at: new Date().toISOString()}).eq('id', id);
    if (error) throw error;
  },
  async publish(run) {
    if (DEMO) return;
    const now = new Date().toISOString();
    await sb.from('runs').update({status: 'published'}).eq('id', run.id);
    await sb.from('picks').update({published: true, published_at: now}).eq('run_id', run.id);
  },
  async settings() {
    if (DEMO) return demoData.settings;
    const {data} = await sb.from('settings').select('*').eq('id', 1).single();
    return data;
  },
  async saveSettings(v) {
    if (DEMO) return Object.assign(demoData.settings, v);
    const {error} = await sb.from('settings').update({...v, updated_at: new Date().toISOString()}).eq('id', 1);
    if (error) throw error;
  },
  async signed(path) {
    if (!path) return null;
    if (DEMO) return demoData.files?.[path] ?? null;
    const {data} = await sb.storage.from('reels').createSignedUrl(path, 3600 * 6);
    return data?.signedUrl;
  },
  async dispatch(step, extra = {}) {
    if (DEMO) return toast(`(demo) Se lanzaría: ${step}`);
    const {data: s} = await sb.auth.getSession();
    const r = await fetch(`${CFG.SUPABASE_URL}/functions/v1/dispatch`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json', Authorization: `Bearer ${s.session.access_token}`, apikey: CFG.SUPABASE_ANON_KEY},
      body: JSON.stringify({step, ...extra}),
    });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || r.statusText);
    toast('Lanzado. Recibirás un aviso en Telegram.');
    return d;
  },
  async ghStatus() {
    if (DEMO) return [];
    try {
      const {data: s} = await sb.auth.getSession();
      const r = await fetch(`${CFG.SUPABASE_URL}/functions/v1/dispatch`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', Authorization: `Bearer ${s.session.access_token}`, apikey: CFG.SUPABASE_ANON_KEY},
        body: JSON.stringify({action: 'status'}),
      });
      return r.ok ? r.json() : [];
    } catch {
      return [];
    }
  },
  async view(name) {
    if (DEMO) return demoData.views?.[name] ?? [];
    const {data} = await sb.from(name).select('*');
    return data ?? [];
  },
  async logs(runId) {
    if (DEMO) return demoData.logs ?? [];
    const {data} = await sb.from('run_logs').select('step,level,message,created_at').eq('run_id', runId).order('created_at', {ascending: false}).limit(40);
    return data ?? [];
  },
  async monthCost() {
    if (DEMO) return demoData.monthCost ?? 0;
    const first = new Date();
    first.setDate(1);
    const {data} = await sb.from('api_usage').select('provider,cost_usd').gte('day', first.toISOString().slice(0, 10));
    return (data ?? []).reduce((a, r) => a + Number(r.cost_usd || 0), 0);
  },
  async saveMetrics(run, m) {
    if (DEMO) return toast('(demo) métricas guardadas');
    const {error} = await sb.from('content_metrics').insert({run_id: run.id, hook_text: run.script?.hook, ...m});
    if (error) throw error;
  },
  async pronunciations() {
    if (DEMO) return demoData.pronunciations ?? [];
    const {data} = await sb.from('pronunciations').select('*').order('word');
    return data ?? [];
  },
  async savePron(word, say_as) {
    if (DEMO) return;
    await sb.from('pronunciations').upsert({word, say_as});
  },
  async delPron(word) {
    if (DEMO) return;
    await sb.from('pronunciations').delete().eq('word', word);
  },
};

// ------------------------------------------------------------------ estado
const state = {runs: [], run: null, settings: null, view: 'today'};

function show(view) {
  state.view = view;
  document.querySelectorAll('.view').forEach((v) => v.classList.add('hidden'));
  $(`#view-${view}`).classList.remove('hidden');
  document.querySelectorAll('.tabs button').forEach((b) => b.classList.toggle('active', b.dataset.view === view));
  ({today: renderToday, analysis: renderAnalysis, history: renderHistory, settings: renderSettings})[view]();
  window.scrollTo(0, 0);
}

function sheet(html, onMount) {
  const s = $('#sheet');
  $('.sheet-body', s).innerHTML = html;
  s.classList.remove('hidden');
  s.onclick = (e) => e.target === s && s.classList.add('hidden');
  onMount?.($('.sheet-body', s));
}
const closeSheet = () => $('#sheet').classList.add('hidden');

async function refresh() {
  [state.runs, state.settings] = await Promise.all([api.runs(), api.settings()]);
  state.run = state.runs[0] ?? null;
  const chip = $('#auto-chip');
  chip.textContent = state.settings?.paused ? '⏸ En pausa' : `▶ Auto · ${String(state.settings?.generation_hour ?? 10).padStart(2, '0')}:00`;
  chip.className = `chip ${state.settings?.paused ? 'warn' : 'ok'}`;
}

// ------------------------------------------------------------------ HOY
function pickCard(p, i, editable) {
  const last = p.last10_values || [];
  const max = Math.max(1, ...last, p.line + 1);
  const bars = last.map((v) => `<i class="${v > p.line ? 'hit' : ''}" style="height:${Math.max(6, (v / max) * 100)}%"></i>`).join('');
  const h = p.hit_rates || {};
  const odds = p.ref_odds
    ? `<b>${fmt(p.ref_odds)}</b><span>cuota ref.${p.odds_verified ? ' ✓' : ''}</span>`
    : `<b>${fmt(p.min_value_odds)}</b><span>valor desde</span>`;
  return `<div class="card pick">
    <div class="row between"><span class="chip">${i + 1} · ${esc(p.competition)} · ${esc((p.kickoff || '').slice(11, 16))}</span>
      ${p.conditional ? '<span class="chip warn">Si es titular</span>' : p.lineup_status === 'starting' ? '<span class="chip ok">Titular ✓</span>' : ''}</div>
    <div style="margin-top:8px"><b>${esc(p.player_name)}</b> <span class="muted">${esc(p.team)} vs ${esc(p.opponent)}</span></div>
    <div class="sel">${esc(p.selection_text)}</div>
    <div class="stats">
      <div class="stat"><b>${pct(p.prob)}</b><span>prob. modelo</span></div>
      <div class="stat"><b>${fmt(p.fair_odds)}</b><span>cuota justa</span></div>
      <div class="stat">${odds}</div>
      <div class="stat"><b>${h.l10 ? `${h.l10[0]}/${h.l10[1]}` : '—'}</b><span>últ. 10</span></div>
    </div>
    <div class="bars">${bars}</div>
    <ul class="reasons">${(p.reasons || []).map((r) => `<li>${esc(r)}</li>`).join('')}</ul>
    <div class="small muted" style="margin-top:8px">Confianza ${fmt(p.confidence, 0)}/100 · muestra ${p.sample_n} partidos · minutos esperados ${p.expected_minutes}'${p.ev != null ? ` · EV ${fmt(p.ev * 100, 1)}%` : ''}${p.odds_source ? ` · ${esc(p.odds_source)}` : ''}</div>
    ${editable ? `<div class="btns"><button data-act="swap" data-i="${i}">Cambiar selección</button><button data-act="odds" data-i="${i}">Cuota verificada</button></div>` : ''}
  </div>`;
}

async function renderToday() {
  const el = $('#view-today');
  const r = state.run;
  if (!r) {
    el.innerHTML = `<div class="card"><h1>Sin ejecuciones todavía</h1><p class="muted">Lanza la primera generación manualmente.</p>
      <button class="primary" id="go-all">Generar contenido de hoy</button></div>`;
    $('#go-all').onclick = () => api.dispatch('all');
    return;
  }
  const [label, cls] = STATUS[r.status] || [r.status, ''];
  const picks = r.picks || [];
  const editable = !['published'].includes(r.status);
  const video = await api.signed(r.video_path);
  const s = r.script || {};
  el.innerHTML = `
    <div class="card">
      <div class="row between"><b>${esc(r.run_date)}</b><span class="chip ${cls}">${label}</span></div>
      <div class="muted small" style="margin-top:6px">${esc(r.stage_detail || '')} · v${r.version}${r.duration_s ? ` · ${fmt(r.duration_s, 1)} s` : ''}</div>
      ${r.error ? `<div class="small" style="color:var(--coral);margin-top:8px">${esc(r.error)}</div>` : ''}
      <div class="btns three">
        <button data-act="all">Todo de nuevo</button><button data-act="refresh">Actualizar</button><button data-act="logs">Registro</button>
      </div>
    </div>
    ${video ? `<div class="card"><video src="${video}" controls playsinline preload="metadata"></video>
      <div class="btns"><a class="btn primary" href="${video}" download="tridente-${r.run_date}.mp4">Descargar Reel</a>
      <button data-act="cover">Portada</button></div></div>` : ''}
    ${r.caption ? `<div class="card"><div class="row between"><h2 style="margin:0">Descripción</h2></div>
      <pre class="caption" style="margin-top:10px">${esc(r.caption)}</pre>
      <div class="btns"><button class="primary" data-act="copy-caption">Copiar descripción</button><button data-act="copy-tags">Copiar hashtags</button></div>
      ${r.status === 'ready' || r.status === 'approved' ? '<button style="width:100%;margin-top:8px" data-act="publish">✔ Marcar como publicado</button>' : ''}
    </div>` : ''}
    <h2>Selecciones (${picks.length})</h2>
    ${picks.map((p, i) => pickCard(p, i, editable)).join('') || '<p class="muted">Sin selecciones.</p>'}
    ${picks.some((p) => p.conditional) ? '<button style="width:100%" data-act="verify">Comprobar alineaciones ahora</button>' : ''}
    ${s.hook ? `<h2>Guion <span class="muted small">(${esc(s.source || '')})</span></h2>
    <div class="card" id="script-form">
      <label>Gancho</label><textarea data-k="hook">${esc(s.hook)}</textarea>
      <label>Presentación</label><textarea data-k="intro">${esc(s.intro)}</textarea>
      ${(s.picks || []).map((t, i) => `<label>Selección ${i + 1}</label><textarea data-k="pick" data-i="${i}">${esc(t)}</textarea>`).join('')}
      <label>Cierre</label><textarea data-k="outro">${esc(s.outro)}</textarea>
      <div class="small muted">Si editas el guion, revisa que todas las cifras coincidan con el análisis.</div>
      <div class="btns"><button class="primary" data-act="save-script">Guardar y regenerar voz</button><button data-act="regen-script">Nuevo guion (IA)</button></div>
    </div>` : ''}
    <h2>Regenerar</h2>
    <div class="btns three"><button data-act="voice">Voz + vídeo</button><button data-act="render">Solo vídeo</button><button data-act="caption">Descripción</button></div>
  `;
  el.onclick = (e) => onTodayAction(e, r);
}

async function onTodayAction(e, r) {
  const b = e.target.closest('[data-act]');
  if (!b) return;
  const act = b.dataset.act;
  try {
    if (act === 'refresh') return refresh().then(renderToday);
    if (act === 'all') return confirm('¿Rehacer todo el análisis y el vídeo de hoy?') && api.dispatch('all', {date: r.run_date});
    if (act === 'voice' || act === 'render' || act === 'caption') return api.dispatch(act, {run_id: r.id, only: act === 'caption'});
    if (act === 'verify') return api.dispatch('verify', {run_id: r.id});
    if (act === 'regen-script') return api.dispatch('script', {run_id: r.id});
    if (act === 'copy-caption') return copy(r.caption, 'Descripción copiada');
    if (act === 'copy-tags') return copy((r.hashtags || []).join(' '), 'Hashtags copiados');
    if (act === 'cover') {
      const url = await api.signed(r.cover_path);
      return url ? sheet(`<img src="${url}" style="width:100%;border-radius:12px"><a class="btn primary" style="width:100%;margin-top:10px" href="${url}" download>Descargar portada</a>`) : toast('Sin portada');
    }
    if (act === 'publish') {
      if (!confirm('¿Confirmas que ya lo has publicado en Instagram? Las selecciones quedarán bloqueadas en el historial.')) return;
      await api.publish(r);
      toast('Marcado como publicado');
      return refresh().then(renderToday);
    }
    if (act === 'logs') {
      const logs = await api.logs(r.id);
      const gh = await api.ghStatus();
      return sheet(`<h2>Ejecuciones en la nube</h2>${gh.map((w) => `<div class="list-item"><span>${esc(w.name)}<br><span class="small muted">${new Date(w.created_at).toLocaleString('es-ES')}</span></span><a class="chip ${w.conclusion === 'success' ? 'ok' : w.conclusion === 'failure' ? 'err' : 'warn'}" href="${w.url}" target="_blank">${esc(w.conclusion || w.status)}</a></div>`).join('') || '<p class="muted">—</p>'}
        <h2>Registro</h2><div class="log">${logs.map((l) => `[${l.created_at?.slice(11, 19)}] ${l.level.toUpperCase()} ${l.step}: ${esc(l.message)}`).join('\n')}</div>`);
    }
    if (act === 'save-script') {
      const f = $('#script-form');
      const s = {...r.script, picks: [...(r.script.picks || [])], source: 'editado'};
      f.querySelectorAll('textarea').forEach((t) => (t.dataset.k === 'pick' ? (s.picks[+t.dataset.i] = t.value.trim()) : (s[t.dataset.k] = t.value.trim())));
      await api.updateRun(r.id, {script: s});
      await api.dispatch('voice', {run_id: r.id});
      return;
    }
    if (act === 'odds') {
      const i = +b.dataset.i;
      const p = r.picks[i];
      const v = prompt(`Cuota verificada en tu casa (decimal) para:\n${p.player_name} · ${p.selection_text}\nCuota justa: ${fmt(p.fair_odds)} · valor desde ${fmt(p.min_value_odds)}`, p.ref_odds ?? '');
      if (!v) return;
      const odds = parseFloat(v.replace(',', '.'));
      if (!(odds > 1)) return toast('Cuota no válida');
      r.picks[i] = {...p, manual_odds: odds, ref_odds: odds, odds_verified: true, ev: p.prob * odds - 1, odds_source: 'Introducida manualmente'};
      await api.updateRun(r.id, {picks: r.picks});
      toast(`EV ${fmt((p.prob * odds - 1) * 100, 1)}% · ${p.prob * odds - 1 >= 0 ? 'con valor' : 'SIN valor'}`);
      return renderToday();
    }
    if (act === 'swap') return swapSheet(r, +b.dataset.i);
  } catch (err) {
    toast(err.message || String(err));
  }
}

function swapSheet(r, i) {
  const cands = (r.analysis?.candidates || []).filter((c) => !r.picks.some((p) => p.player_id === c.player_id && p.market === c.market));
  sheet(`<h2>Sustituir selección ${i + 1}</h2><p class="muted small">Candidatos ordenados por puntuación del modelo.</p>
    ${cands.slice(0, 40).map((c, j) => `<div class="list-item"><div><b>${esc(c.player_name)}</b> <span class="muted small">${esc(c.team)}</span><br>
      <span>${esc(c.selection_text)}</span><br><span class="small muted">${pct(c.prob)} · últ.10 ${c.hit_rates.l10.join('/')} · conf. ${fmt(c.confidence, 0)}</span></div>
      <button data-j="${j}">Elegir</button></div>`).join('')}`, (body) => {
    body.onclick = async (e) => {
      const btn = e.target.closest('button[data-j]');
      if (!btn) return;
      const c = {...cands[+btn.dataset.j], rank: r.picks[i].rank};
      r.picks[i] = c;
      await api.updateRun(r.id, {picks: r.picks, needs_lineup_check: r.picks.some((p) => p.conditional)});
      closeSheet();
      if (confirm('Selección cambiada. ¿Regenerar guion, voz y vídeo ahora?')) await api.dispatch('script', {run_id: r.id});
      renderToday();
    };
  });
}

// ------------------------------------------------------------------ ANÁLISIS
function renderAnalysis() {
  const el = $('#view-analysis');
  const a = state.run?.analysis;
  if (!a) return (el.innerHTML = '<p class="muted">Sin análisis.</p>');
  const s = a.summary || {};
  const rej = Object.entries(s.rejected || {}).map(([k, v]) => `<span class="chip">${esc(k)}: ${v}</span>`).join(' ');
  el.innerHTML = `
    <div class="card"><div class="grid2">
      <div><div class="kpi">${s.fixtures ?? 0}</div><span class="muted small">partidos</span></div>
      <div><div class="kpi">${s.players_evaluated ?? 0}</div><span class="muted small">jugadores evaluados</span></div>
      <div><div class="kpi">${s.candidates ?? 0}</div><span class="muted small">candidatos válidos</span></div>
      <div><div class="kpi">${s.odds_found ?? 0}</div><span class="muted small">cuotas encontradas</span></div></div>
      <div class="small muted" style="margin-top:10px">Fuente: ${esc(a.source || '')} · ${esc((a.generated_at || '').slice(0, 16).replace('T', ' '))} UTC</div>
      <div class="row wrap" style="margin-top:8px;gap:6px">${rej}</div></div>
    <h2>Partidos</h2><div class="card">${(a.fixtures || []).map((f) => `<div class="list-item"><span>${esc(f.label)}<br><span class="small muted">${esc(f.competition)}${f.referee ? ' · ' + esc(f.referee) : ''}</span></span><span class="chip">${esc((f.kickoff || '').slice(11, 16))}</span></div>`).join('')}</div>
    <h2>Mercado</h2><select id="mk-filter"><option value="">Todos</option>${Object.entries(MARKETS).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select>
    <div id="cands"></div>`;
  const draw = () => {
    const m = $('#mk-filter').value;
    $('#cands').innerHTML = (a.candidates || []).filter((c) => !m || c.market === m).slice(0, 40).map((c, i) => pickCard(c, i, false)).join('');
  };
  $('#mk-filter').onchange = draw;
  draw();
}

// ------------------------------------------------------------------ HISTORIAL
async function renderHistory() {
  const el = $('#view-history');
  const [perf, markets] = await Promise.all([api.view('v_pick_performance'), api.view('v_market_performance')]);
  const p = perf[0] || {};
  el.innerHTML = `
    <div class="card"><div class="grid2">
      <div><div class="kpi">${p.hit_rate_pct ?? '—'}%</div><span class="muted small">acierto (${p.wins ?? 0}/${p.settled ?? 0})</span></div>
      <div><div class="kpi">${p.roi_pct ?? '—'}%</div><span class="muted small">rentabilidad teórica</span></div>
      <div><div class="kpi">${p.avg_prob_pct ?? '—'}%</div><span class="muted small">prob. media estimada</span></div>
      <div><div class="kpi">${p.units_profit ?? '—'}</div><span class="muted small">unidades (stake 1)</span></div></div>
      <div class="small muted" style="margin-top:8px">Solo selecciones publicadas. Las falladas nunca se modifican.</div></div>
    <h2>Por mercado</h2><div class="card"><table><tr><th>Mercado</th><th>Liq.</th><th>Acierto</th><th>Prob.</th></tr>
      ${markets.map((m) => `<tr><td>${MARKETS[m.market] || esc(m.market)}</td><td>${m.settled}</td><td>${m.hit_rate_pct ?? '—'}%</td><td>${m.avg_prob_pct ?? '—'}%</td></tr>`).join('')}</table></div>
    <h2>Vídeos</h2><div class="card">${state.runs.map((r, i) => `<div class="list-item"><span><b>${esc(r.run_date)}</b> <span class="small muted">v${r.version}</span><br>
      <span class="small muted">${(r.picks || []).map((p) => esc(p.player_name)).join(' · ')}</span></span>
      <span class="row"><span class="chip ${STATUS[r.status]?.[1] || ''}">${STATUS[r.status]?.[0] || r.status}</span><button data-i="${i}" data-act="open">›</button></span></div>`).join('')}</div>`;
  el.onclick = async (e) => {
    const b = e.target.closest('[data-act="open"]');
    if (!b) return;
    const r = state.runs[+b.dataset.i];
    sheet(`<h2>${esc(r.run_date)} · ${STATUS[r.status]?.[0] || r.status}</h2>
      <button style="width:100%" id="h-open">Abrir en "Hoy"</button>
      <h2>Métricas de Instagram</h2>
      <div class="grid2"><div><label>Visualizaciones</label><input id="m-views" inputmode="numeric"></div><div><label>Tiempo medio (s)</label><input id="m-watch" inputmode="decimal"></div>
      <div><label>Me gusta</label><input id="m-likes" inputmode="numeric"></div><div><label>Comentarios</label><input id="m-comments" inputmode="numeric"></div>
      <div><label>Compartidos</label><input id="m-shares" inputmode="numeric"></div><div><label>Guardados</label><input id="m-saves" inputmode="numeric"></div></div>
      <label>% que supera los 3 s (si lo tienes)</label><input id="m-ret" inputmode="decimal">
      <button class="primary" style="width:100%" id="m-save">Guardar métricas</button>`, (body) => {
      $('#h-open', body).onclick = () => {
        state.run = r;
        closeSheet();
        show('today');
      };
      $('#m-save', body).onclick = async () => {
        const n = (id) => ($(id, body).value ? Number($(id, body).value.replace(',', '.')) : null);
        await api.saveMetrics(r, {views: n('#m-views'), avg_watch_s: n('#m-watch'), likes: n('#m-likes'), comments: n('#m-comments'), shares: n('#m-shares'), saves: n('#m-saves'), retention_3s: n('#m-ret')});
        toast('Métricas guardadas');
        closeSheet();
      };
    });
  };
}

// ------------------------------------------------------------------ AJUSTES
async function renderSettings() {
  const el = $('#view-settings');
  const s = state.settings || {};
  const v = s.voice || {};
  const [cost, prons] = await Promise.all([api.monthCost(), api.pronunciations()]);
  const markets = new Set(s.enabled_markets || []);
  el.innerHTML = `
    <div class="card"><div class="row between"><div><b>Automatización</b><div class="small muted">${s.paused ? 'En pausa: no se generará nada' : 'Activa'}</div></div>
      <button id="pause" class="${s.paused ? 'primary' : 'danger'}">${s.paused ? 'Reactivar' : 'Pausar'}</button></div></div>
    <div class="card"><div class="row between"><div><b>Gasto variable del mes</b><div class="small muted">APIs con coste por uso (voz, IA, datos)</div></div>
      <div class="kpi">${fmt(cost)} $</div></div><div class="small muted">Presupuesto: ${fmt(s.monthly_budget_usd)} $ · al superarlo, el guion pasa a plantilla y se te avisa.</div></div>
    <h2>Horario</h2><div class="card">
      <label>Hora de generación (Madrid)</label><input id="s-hour" type="number" min="6" max="22" value="${s.generation_hour ?? 10}">
      <div class="switch"><span>Adelantar según el primer partido</span><input id="s-adapt" type="checkbox" ${s.adaptive_schedule ? 'checked' : ''}></div>
      <label>Horas antes del primer partido</label><input id="s-lead" type="number" step="0.5" value="${s.lead_hours ?? 3}"></div>
    <h2>Modelo</h2><div class="card">
      <div class="grid2"><div><label>Mín. selecciones</label><input id="s-min" type="number" min="1" max="3" value="${s.min_picks}"></div>
      <div><label>Máx. selecciones</label><input id="s-max" type="number" min="1" max="3" value="${s.max_picks}"></div>
      <div><label>Prob. mínima (con cuota)</label><input id="s-minp" type="number" step="0.01" value="${s.min_probability}"></div>
      <div><label>EV mínimo</label><input id="s-edge" type="number" step="0.01" value="${s.min_edge}"></div>
      <div><label>Banda prob. (sin cuota) desde</label><input id="s-lo" type="number" step="0.01" value="${s.target_prob_low}"></div>
      <div><label>hasta</label><input id="s-hi" type="number" step="0.01" value="${s.target_prob_high}"></div>
      <div><label>Muestra mínima (partidos)</label><input id="s-sample" type="number" value="${s.min_sample}"></div>
      <div><label>Guion</label><select id="s-llm">${['anthropic', 'openai', 'template'].map((o) => `<option ${s.llm_provider === o ? 'selected' : ''}>${o}</option>`).join('')}</select></div></div>
      <label>Mercados activos</label><div class="row wrap" style="gap:6px">${Object.entries(MARKETS).map(([k, l]) => `<label class="chip"><input type="checkbox" class="mk" value="${k}" ${markets.has(k) ? 'checked' : ''} style="width:auto;margin:0 6px 0 0">${l}</label>`).join('')}</div></div>
    <h2>Voz (ElevenLabs)</h2><div class="card">
      <label>Modelo</label><input id="v-model" value="${esc(v.model_id || 'eleven_multilingual_v2')}">
      <div class="grid2"><div><label>Estabilidad (0-1)</label><input id="v-stab" type="number" step="0.01" value="${v.stability ?? 0.38}"></div>
      <div><label>Similitud (0-1)</label><input id="v-sim" type="number" step="0.01" value="${v.similarity_boost ?? 0.8}"></div>
      <div><label>Expresividad / style (0-1)</label><input id="v-style" type="number" step="0.01" value="${v.style ?? 0.32}"></div>
      <div><label>Velocidad (0.7-1.2)</label><input id="v-speed" type="number" step="0.01" value="${v.speed ?? 1.06}"></div></div></div>
    <h2>Otros</h2><div class="card"><div class="grid2">
      <div><label>Presupuesto mensual ($)</label><input id="s-budget" type="number" value="${s.monthly_budget_usd}"></div>
      <div><label>Vídeos guardados</label><input id="s-keep" type="number" value="${s.keep_videos}"></div></div>
      <label>Nombre de marca</label><input id="s-brand" value="${esc(s.brand?.name || 'TRIDENTE')}">
      <label>Usuario de Instagram</label><input id="s-handle" value="${esc(s.brand?.handle || '')}"></div>
    <button class="primary" style="width:100%" id="save-settings">Guardar ajustes</button>
    <h2>Pronunciación</h2><div class="card"><p class="small muted">Cómo debe leer la voz nombres difíciles (los subtítulos mantienen el original).</p>
      ${prons.map((p) => `<div class="list-item"><span><b>${esc(p.word)}</b> → ${esc(p.say_as)}</span><button data-del="${esc(p.word)}">✕</button></div>`).join('')}
      <div class="grid2"><input id="p-word" placeholder="Szoboszlai"><input id="p-say" placeholder="Sobosláy"></div><button style="width:100%" id="p-add">Añadir</button></div>
    ${DEMO ? '' : '<button style="width:100%;margin-top:16px" id="logout">Cerrar sesión</button>'}`;
  const num = (id) => parseFloat($(id).value);
  $('#pause').onclick = async () => {
    await api.saveSettings({paused: !s.paused});
    await refresh();
    renderSettings();
  };
  $('#save-settings').onclick = async () => {
    try {
      await api.saveSettings({
        generation_hour: parseInt($('#s-hour').value), adaptive_schedule: $('#s-adapt').checked, lead_hours: num('#s-lead'),
        min_picks: parseInt($('#s-min').value), max_picks: parseInt($('#s-max').value), min_probability: num('#s-minp'),
        min_edge: num('#s-edge'), target_prob_low: num('#s-lo'), target_prob_high: num('#s-hi'), min_sample: parseInt($('#s-sample').value),
        llm_provider: $('#s-llm').value, enabled_markets: [...document.querySelectorAll('.mk:checked')].map((c) => c.value),
        voice: {...v, model_id: $('#v-model').value.trim(), stability: num('#v-stab'), similarity_boost: num('#v-sim'), style: num('#v-style'), speed: num('#v-speed'), use_speaker_boost: true},
        monthly_budget_usd: num('#s-budget'), keep_videos: parseInt($('#s-keep').value),
        brand: {name: $('#s-brand').value.trim(), handle: $('#s-handle').value.trim()},
      });
      await refresh();
      toast('Ajustes guardados');
    } catch (e) {
      toast(e.message);
    }
  };
  $('#p-add').onclick = async () => {
    const w = $('#p-word').value.trim();
    const sa = $('#p-say').value.trim();
    if (w && sa) {
      await api.savePron(w, sa);
      renderSettings();
    }
  };
  el.querySelectorAll('[data-del]').forEach((b) => (b.onclick = async () => (await api.delPron(b.dataset.del), renderSettings())));
  if ($('#logout')) $('#logout').onclick = async () => (await sb.auth.signOut(), location.reload());
}

// ------------------------------------------------------------------ arranque
async function start() {
  await initData();
  const session = await api.session();
  if (!session) {
    $('#login').classList.remove('hidden');
    $('#login-btn').onclick = async () => {
      try {
        await api.login($('#login-email').value.trim());
        $('#login-msg').textContent = 'Revisa tu email y abre el enlace desde este móvil.';
      } catch (e) {
        $('#login-msg').textContent = e.message;
      }
    };
    return;
  }
  if (DEMO) document.querySelector('main').insertAdjacentHTML('afterbegin', '<div class="card" style="border-color:#ffd23d"><b>Modo demo</b> · datos ficticios de prueba. Configura <code>config.js</code> con tu Supabase para usar el panel real.</div>');
  $('#tabs').classList.remove('hidden');
  document.querySelectorAll('.tabs button').forEach((b) => (b.onclick = () => show(b.dataset.view)));
  await refresh();
  show(new URLSearchParams(location.search).get('view') || 'today');
  if (!DEMO) sb.channel('runs').on('postgres_changes', {event: '*', schema: 'public', table: 'runs'}, async () => {
    await refresh();
    if (state.view === 'today') renderToday();
  }).subscribe();
}
start().catch((e) => {
  document.body.insertAdjacentHTML('beforeend', `<p style="padding:20px;color:#ff5a5f">${esc(e.message)}</p>`);
});
