(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const PROXY = document.querySelector('meta[name="compass-proxy"]')?.content.trim() || '';
  const DESK_KEY = 'compass-desk';
  const MODE_KEY = 'compass-mode';

  const TOPICS = [
    ['Before you arrive', ['How do I get my I-20 from UMBC?', 'How much is the SEVIS fee?', 'What do I need for my visa interview?', 'Do I have to make my social media public?', 'How early can I arrive before classes?']],
    ['Travel ban & policy', ['Is Nigeria on the travel ban?', 'What happened to the duration of status rule?', 'Is the $70,000 OPT fee in effect?', 'Is it safe to fly domestically if my I-94 expired?']],
    ['Staying in status', ['How many credits do grad students need?', 'Can I take all my classes online?', 'I need to drop to part time', 'Can my I-20 be extended?']],
    ['Jobs, CPT & OPT', ['How many hours can I work on campus?', 'Can I do an internship during my masters?', 'When can I apply for OPT?', 'How do I get a Social Security Number?', 'Do I have to file taxes if I didn\'t work?']],
    ['Travel', ['How do I get a travel signature?', 'What should I carry when I come back from break?', 'My F-1 visa expired, can I still stay?', 'Can I go to Canada with an expired visa?']],
    ['Campus life', ['Where can I live as a grad student?', 'Where can I buy Indian groceries?', 'How do I get from BWI airport to campus?', 'Is there a gym on campus?', 'I\'m stressed and homesick, who can I talk to?']],
    ['Life in the U.S.', ['How do I open a bank account?', 'Can I drive with my home country licence?', 'Is weed legal in Maryland for international students?', 'How much should I tip?', 'How cold does it get in winter?']],
  ];
  const STARTERS = [
    ['Jobs', 'When can I apply for OPT?'], ['Policy', 'Is CPT still allowed after the new SEVP rules?'],
    ['Arrival', 'How do I get from BWI airport to campus?'], ['Travel', 'What should I carry when I come back from break?'],
    ['Money', 'Do I need an SSN to open a bank account?'], ['Campus', 'Where can I buy Indian groceries near campus?'],
  ];
  const SYSTEM = `You are Compass, an assistant for UMBC international students, used by UMBC Global Ambassadors.
Answer in at most 170 words, warmly and plainly, for a student who may be new to the U.S.
Use the numbered SOURCES for anything about UMBC, immigration, visas, work authorisation, travel rules or deadlines, and cite them inline like [1].
Never state an immigration rule, fee, date or deadline that is not in the sources. If the sources do not cover it, say so and point to ISSS (isss.umbc.edu/contact) or a Global Ambassador (umbc.edu/global).
For general life-in-the-U.S. questions not covered by the sources you may use general knowledge, and say that it is general guidance.
You are not a lawyer: for decisions about status, tell the student to confirm with an ISSS advisor. If anyone is in danger, give 911 and UMBC Police 410-455-5555 first.`;

  const state = { engine: null, ix: null, mode: 'grounded', key: '', model: 'claude-haiku-5-5', history: [] };
  const store = {
    get(k, s = localStorage) { try { return s.getItem(k); } catch { return null; } },
    set(k, v, s = localStorage) { try { v == null ? s.removeItem(k) : s.setItem(k, v); } catch { /* storage unavailable */ } },
  };

  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const icon = d => `<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
  const ICONS = {
    up: icon('<path d="M7 11v9H4v-9zM7 11l4-8a2 2 0 0 1 3 2l-1 4h5a2 2 0 0 1 2 2l-2 7a2 2 0 0 1-2 2H7"/>'),
    down: icon('<path d="M17 13V4h3v9zM17 13l-4 8a2 2 0 0 1-3-2l1-4H6a2 2 0 0 1-2-2l2-7a2 2 0 0 1 2-2h9"/>'),
    copy: icon('<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a1 1 0 0 1 1-1h10"/>'),
    info: icon('<circle cx="12" cy="12" r="9"/><path d="M12 8v.01M11 12h1v5h1"/>'),
    chat: icon('<path d="M4 5h16v11H8l-4 4z"/>'),
    chev: icon('<path d="m9 6 6 6-6 6"/>'),
    phone: icon('<path d="M5 4h4l2 5-3 2a11 11 0 0 0 5 5l2-3 5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>'),
  };

  const linkify = html => html.replace(/\b((?:https?:\/\/)?(?:[a-z0-9-]+\.)+(?:edu|gov|com|org)(?:\/[\w\-./#?=]*[\w/])?)/gi, m => {
    const url = m.startsWith('http') ? m : 'https://' + m;
    return `<a href="${url}" target="_blank" rel="noopener">${m}</a>`;
  });

  function paragraphs(text, sources) {
    return text.trim().split(/\n{2,}/).map(block => {
      const lines = block.split('\n');
      const cite = s => s.replace(/\[(\d+)\]/g, (m, n) => sources[n - 1] ? `<sup><a href="${esc(sources[n - 1].url)}" target="_blank" rel="noopener">${n}</a></sup>` : m);
      if (lines.every(l => /^\s*[-*•]\s+/.test(l))) return `<ul>${lines.map(l => `<li>${cite(linkify(esc(l.replace(/^\s*[-*•]\s+/, ''))))}</li>`).join('')}</ul>`;
      return `<p>${cite(linkify(esc(block))).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')}</p>`;
    }).join('');
  }

  const fmtDate = iso => { const d = new Date(iso + 'T12:00:00'); return isNaN(d) ? iso : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }); };
  const host = url => { try { return new URL(url).hostname.replace(/^www\./, ''); } catch { return 'general guidance'; } };

  function scrollDown() { const t = $('thread'); t.scrollTop = t.scrollHeight; }

  function addUser(q) {
    $('welcome')?.remove();
    const el = document.createElement('div');
    el.className = 'msg-user';
    el.innerHTML = `<p>${esc(q)}</p>`;
    $('thread').append(el);
    scrollDown();
  }

  function addTyping() {
    const el = document.createElement('article');
    el.className = 'msg-bot';
    el.innerHTML = '<div class="bot-head"><span class="who">Compass</span></div><span class="typing" aria-label="Compass is writing"><i></i><i></i><i></i></span>';
    $('thread').append(el);
    scrollDown();
    return el;
  }

  function relatedTitles(ans) {
    const shown = new Set(ans.chunks.map(c => c.doc));
    const top = ans.hits?.[0]?.score || 0;
    const out = [];
    for (const h of ans.hits || []) {
      if (ans.route === 'answer' && h.score < 0.6 * top) break;
      if (shown.has(h.chunk.doc) || out.some(o => o.doc === h.chunk.doc)) continue;
      out.push({ doc: h.chunk.doc, title: h.chunk.title });
      if (out.length === 3) break;
    }
    return out;
  }

  function render(el, q, ans, opts = {}) {
    const sources = opts.sources || ans.sources;
    const kind = { emergency: 'emergency', detained: 'emergency' }[ans.route] || '';
    el.className = `msg-bot ${kind}`;
    let badge = '';
    if (ans.route === 'emergency' || ans.route === 'detained') badge = '<span class="badge alert">Get help now</span>';
    else if (ans.route === 'answer') badge = opts.claude ? `<span class="badge high">Claude · ${sources.length} sources</span>`
      : ans.confidence >= 0.6 ? '<span class="badge high">Verified source</span>' : '<span class="badge mid">Closest match</span>';
    else if (ans.route === 'fallback') badge = '<span class="badge">Not in knowledge base</span>';

    const body = opts.claude ? paragraphs(opts.text, sources) : paragraphs(ans.text, sources);
    const note = ans.note ? `<div class="callout">${ICONS.info}<span>${linkify(esc(ans.note))}</span></div>` : '';
    const src = sources.length ? `<div class="sources">${sources.map((s, i) => s.url === 'general'
      ? `<a><span class="n">${i + 1}</span><b>${esc(s.title)}</b><span>general guidance · ${fmtDate(s.verified)}</span></a>`
      : `<a href="${esc(s.url)}" target="_blank" rel="noopener"><span class="n">${i + 1}</span><b>${esc(s.title)}</b><span>${esc(host(s.url))} · verified ${fmtDate(s.verified)}</span></a>`).join('')}</div>` : '';
    const related = !opts.claude && (ans.route === 'fallback' || ans.route === 'answer') ? relatedTitles(ans) : [];
    const relHtml = related.length ? `<div class="related">${related.map(r => `<button type="button" data-ask="${esc(r.title)}">${esc(r.title)}</button>`).join('')}</div>` : '';
    const callBtns = kind ? `<a class="chip-btn gold" href="tel:911">${ICONS.phone}Call 911</a><a class="chip-btn" href="tel:+14104555555">${ICONS.phone}UMBC Police</a>` : '';
    const ambassador = ans.route === 'fallback' ? `<a class="chip-btn gold" href="https://umbc.edu/global/" target="_blank" rel="noopener">${ICONS.chat}Ask a Global Ambassador</a>` : '';
    const feedback = ans.route === 'answer' ? `<button class="chip-btn" data-fb="up" aria-pressed="false" aria-label="Helpful">${ICONS.up}</button><button class="chip-btn" data-fb="down" aria-pressed="false" aria-label="Not helpful">${ICONS.down}</button><button class="chip-btn" data-copy>${ICONS.copy}Copy</button>` : '';

    el.innerHTML = `<div class="bot-head"><span class="who">Compass</span>${badge}</div>
      <div class="bot-body">${body}</div>${note}${src}
      <div class="bot-actions">${callBtns}${ambassador}${feedback}<span class="thanks" aria-live="polite"></span></div>${relHtml}`;

    el.querySelectorAll('[data-ask]').forEach(b => b.addEventListener('click', () => ask(b.dataset.ask)));
    el.querySelectorAll('[data-fb]').forEach(b => b.addEventListener('click', () => {
      el.querySelectorAll('[data-fb]').forEach(x => x.setAttribute('aria-pressed', x === b));
      el.querySelector('.thanks').textContent = b.dataset.fb === 'up' ? 'Thanks!' : 'Thanks, logged for the ambassador desk.';
      if (b.dataset.fb === 'down') logDesk(q, 'marked unhelpful');
    }));
    el.querySelector('[data-copy]')?.addEventListener('click', async () => {
      const plain = (opts.claude ? opts.text : ans.text) + (sources.length ? '\n\nSources:\n' + sources.map(s => `${s.title}: ${s.url}`).join('\n') : '');
      try { await navigator.clipboard.writeText(plain); el.querySelector('.thanks').textContent = 'Copied.'; } catch { el.querySelector('.thanks').textContent = 'Copy is blocked in this browser.'; }
    });
    if (ans.route === 'fallback') logDesk(q, 'no verified answer');
    scrollDown();
  }

  async function askClaude(q, ans) {
    const seen = new Set(), ctx = [];
    for (const h of ans.hits) {
      if (ctx.length === 6) break;
      if (seen.has(h.chunk.id)) continue;
      seen.add(h.chunk.id);
      ctx.push(h.chunk);
    }
    const sources = [];
    const numbered = ctx.map(c => {
      let n = sources.findIndex(s => s.url === c.source && s.title === c.title) + 1;
      if (!n) { sources.push({ title: c.title, url: c.source, verified: c.verified }); n = sources.length; }
      return `[${n}] ${c.title} (verified ${c.verified})\n${c.text}`;
    }).join('\n\n');
    const user = `SOURCES:\n${numbered}\n\nQUESTION: ${q}`;
    const messages = [...state.history.slice(-4), { role: 'user', content: user }];

    let text;
    if (PROXY) {
      const res = await fetch(PROXY, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ system: SYSTEM, messages, model: state.model }) });
      if (!res.ok) throw new Error(`proxy ${res.status}`);
      text = (await res.json()).text;
    } else {
      const res = await fetch('https://api.anthropic.com/v1/messages', {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'x-api-key': state.key, 'anthropic-version': '2023-06-01', 'anthropic-dangerous-direct-browser-access': 'true' },
        body: JSON.stringify({ model: state.model, max_tokens: 700, system: SYSTEM, messages }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.error?.message || `API error ${res.status}`);
      text = (data.content || []).map(b => b.text || '').join('').trim();
    }
    state.history.push({ role: 'user', content: q }, { role: 'assistant', content: text });
    const used = sources.filter((_, i) => text.includes(`[${i + 1}]`));
    return { text, sources: used.length ? sources : sources.slice(0, 2), all: sources };
  }

  async function ask(q) {
    q = q.trim();
    if (!q || !state.engine) return;
    addUser(q);
    const el = addTyping();
    const ans = state.engine.respond(q);
    const useClaude = state.mode === 'claude' && (state.key || PROXY) && !['emergency', 'detained', 'greeting'].includes(ans.route);
    if (!useClaude) {
      setTimeout(() => render(el, q, ans), 260);
      return;
    }
    try {
      const out = await askClaude(q, ans);
      const sources = out.all;
      render(el, q, { ...ans, route: 'answer', sources }, { claude: true, text: out.text, sources });
    } catch (err) {
      render(el, q, { ...ans, note: `Claude mode failed (${err.message}), so this is the grounded answer. ${ans.note}`.trim() });
    }
  }

  function deskItems() { try { return JSON.parse(store.get(DESK_KEY) || '[]'); } catch { return []; } }
  function logDesk(q, reason) {
    const items = deskItems();
    items.unshift({ q, reason, at: new Date().toISOString() });
    store.set(DESK_KEY, JSON.stringify(items.slice(0, 200)));
    $('desk-count').textContent = items.length;
  }
  function drawDesk() {
    const items = deskItems();
    $('desk-list').innerHTML = items.length ? items.map(i => `<li>${esc(i.q)}<small>${esc(i.reason)} · ${new Date(i.at).toLocaleString()}</small></li>`).join('')
      : '<li class="empty">Nothing logged yet. Unanswered questions and thumbs-down answers appear here.</li>';
  }

  function setMode(mode) {
    state.mode = mode;
    const tag = $('mode-tag');
    tag.textContent = mode === 'claude' ? 'Claude' : 'Grounded';
    tag.classList.toggle('claude', mode === 'claude');
    store.set(MODE_KEY, mode);
  }

  function buildSidebar() {
    $('topics').innerHTML = TOPICS.map(([name, qs], i) => `<div class="topic" data-open="${i === 0}">
      <button type="button" aria-expanded="${i === 0}">${esc(name)}${ICONS.chev}</button>
      <ul>${qs.map(q => `<li><button type="button" data-ask="${esc(q)}">${esc(q)}</button></li>`).join('')}</ul></div>`).join('');
    $('topics').querySelectorAll('.topic > button').forEach(b => b.addEventListener('click', () => {
      const open = b.parentElement.dataset.open !== 'true';
      b.parentElement.dataset.open = open;
      b.setAttribute('aria-expanded', open);
    }));
    $('topics').querySelectorAll('[data-ask]').forEach(b => b.addEventListener('click', () => { closeSide(); ask(b.dataset.ask); }));
    $('starters').innerHTML = STARTERS.map(([tag, q]) => `<button type="button" class="starter" data-ask="${esc(q)}"><small>${esc(tag)}</small><span>${esc(q)}</span></button>`).join('');
    $('starters').querySelectorAll('[data-ask]').forEach(b => b.addEventListener('click', () => ask(b.dataset.ask)));
  }

  const openSide = () => { $('side').classList.add('open'); $('scrim').hidden = false; };
  const closeSide = () => { $('side').classList.remove('open'); $('scrim').hidden = true; };

  function wire() {
    const box = $('q');
    const grow = () => { box.style.height = 'auto'; box.style.height = Math.min(box.scrollHeight, 160) + 'px'; $('send').disabled = !box.value.trim(); };
    box.addEventListener('input', grow);
    box.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); $('composer').requestSubmit(); } });
    $('composer').addEventListener('submit', e => { e.preventDefault(); const q = box.value; box.value = ''; grow(); ask(q); });
    $('open-side').addEventListener('click', openSide);
    $('close-side').addEventListener('click', closeSide);
    $('scrim').addEventListener('click', closeSide);

    const dlg = $('settings');
    const syncFields = () => { $('claude-fields').hidden = !(dlg.querySelector('input[name=mode]:checked').value === 'claude') || !!PROXY; };
    $('open-settings').addEventListener('click', () => {
      dlg.querySelector(`input[value=${state.mode}]`).checked = true;
      $('api-key').value = state.key;
      $('model').value = state.model;
      syncFields();
      dlg.showModal();
    });
    dlg.querySelectorAll('input[name=mode]').forEach(r => r.addEventListener('change', syncFields));
    dlg.addEventListener('close', () => {
      if (dlg.returnValue !== 'save') return;
      const mode = dlg.querySelector('input[name=mode]:checked').value;
      state.key = $('api-key').value.trim();
      state.model = $('model').value;
      store.set('compass-key', state.key || null, sessionStorage);
      setMode(mode === 'claude' && !state.key && !PROXY ? 'grounded' : mode);
    });

    $('open-desk').addEventListener('click', () => { drawDesk(); $('desk').showModal(); });
    $('desk-close').addEventListener('click', () => $('desk').close());
    $('desk-clear').addEventListener('click', () => { store.set(DESK_KEY, null); $('desk-count').textContent = 0; drawDesk(); });
    $('desk-export').addEventListener('click', () => {
      const rows = [['question', 'reason', 'time'], ...deskItems().map(i => [i.q, i.reason, i.at])];
      const csv = rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n');
      const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob([csv], { type: 'text/csv' })), download: 'compass-unanswered.csv' });
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });
  }

  async function boot() {
    buildSidebar();
    wire();
    state.key = store.get('compass-key', sessionStorage) || '';
    setMode(store.get(MODE_KEY) === 'claude' && (state.key || PROXY) ? 'claude' : 'grounded');
    $('desk-count').textContent = deskItems().length;
    try {
      const res = await fetch('data/index.json');
      if (!res.ok) throw new Error(res.status);
      state.ix = await res.json();
      state.engine = CompassEngine.createEngine(state.ix);
      const docs = new Set(state.ix.chunks.map(c => c.doc)).size;
      $('status').textContent = `${docs} topics · verified ${fmtDate(state.ix.built)}`;
      $('status').parentElement.classList.add('ready');
      $('verified').textContent = fmtDate(state.ix.built);
      $('q').disabled = false;
      $('q').focus({ preventScroll: true });
      const preset = new URLSearchParams(location.search).get('q');
      if (preset) ask(preset);
    } catch (err) {
      $('status').textContent = `Couldn't load the knowledge base (${err.message}). Refresh to try again.`;
    }
  }

  boot();
})();
