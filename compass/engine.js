/* Compass retrieval engine for the browser. Mirrors compass/text.py, retrieve.py and answer.py; tests/parity checks it. */
(function (root) {
  'use strict';
  const TOKEN_RE = /[a-z0-9]+/g;
  const RRF_K = 60;

  function createEngine(ix) {
    const stop = new Set(ix.text.stopwords);
    const phrases = Object.keys(ix.text.phrases).sort((a, b) => b.length - a.length || (a < b ? -1 : 1));
    const syn = ix.text.synonyms;
    const vocab = ix.vocab;
    const col = new Map(vocab.map((t, i) => [t, i]));
    const chunks = ix.chunks;
    const tf = chunks.map(c => new Map(Object.entries(c.tf).map(([k, v]) => [Number(k), v])));
    const { k1, b } = ix.params;
    const R = ix.router;
    const re = p => new RegExp(p.replace(/\(\?<!\[a-z0-9\]\)/g, '(?<![a-z0-9])'));
    const EMERGENCY = re(R.emergency), DETAINED = re(R.detained), GREETING = re(R.greeting);
    const escapeRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const phraseRes = phrases.map(p => [new RegExp('(?<![a-z0-9])' + escapeRe(p) + '(?![a-z0-9])', 'g'), ' ' + ix.text.phrases[p] + ' ']);

    const fold = s => s.toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/’/g, "'");
    const applyPhrases = s => { for (let i = 0; i < phrases.length; i++) if (s.includes(phrases[i])) s = s.replace(phraseRes[i][0], phraseRes[i][1]); return s; };
    const words = s => s.match(TOKEN_RE) || [];
    const keep = t => !stop.has(t) && (t.length > 1 || /^\d+$/.test(t));
    const undouble = t => (t.length > 3 && t[t.length - 1] === t[t.length - 2] && !'lsz'.includes(t[t.length - 1]) && /[a-z]/.test(t[t.length - 1])) ? t.slice(0, -1) : t;

    function stem(t) {
      if (t.length > 4 && t.endsWith('ies')) return t.slice(0, -3) + 'y';
      if (t.length > 5 && t.endsWith('ing')) return undouble(t.slice(0, -3));
      if (t.length > 4 && t.endsWith('ed')) return undouble(t.slice(0, -2));
      if (t.length > 5 && t.endsWith('ation')) return t.slice(0, -5);
      if (t.length > 4 && t.endsWith('ly')) return t.slice(0, -2);
      if (t.length > 3 && t.endsWith('s') && !t.endsWith('ss') && !t.endsWith('us')) return t.slice(0, -1);
      return t;
    }
    const synonyms = w => syn[w] || syn[stem(w)] || [];

    function queryTokens(text, expand) {
      const out = [];
      for (const t of words(applyPhrases(fold(text)))) {
        if (!keep(t)) continue;
        out.push(stem(t));
        if (expand) for (const s of synonyms(t)) if (stem(s) !== stem(t)) out.push(stem(s));
      }
      return out;
    }

    function queryGroups(text) {
      const groups = [], seen = new Set();
      for (const t of words(applyPhrases(fold(text)))) {
        if (!keep(t) || seen.has(t)) continue;
        seen.add(t);
        groups.push(new Set([stem(t), ...synonyms(t).map(stem)]));
      }
      return groups;
    }

    function osa(a, c, limit) {
      let prev2 = null, prev = Array.from({ length: c.length + 1 }, (_, j) => j);
      for (let i = 1; i <= a.length; i++) {
        const cur = [i];
        for (let j = 1; j <= c.length; j++) {
          const cost = a[i - 1] === c[j - 1] ? 0 : 1;
          cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
          if (i > 1 && j > 1 && a[i - 1] === c[j - 2] && a[i - 2] === c[j - 1]) cur[j] = Math.min(cur[j], prev2[j - 2] + 1);
        }
        if (Math.min(...cur) > limit) return limit + 1;
        prev2 = prev; prev = cur;
      }
      return prev[c.length];
    }

    function correct(query) {
      return words(fold(query)).map(w => {
        if (stop.has(w) || syn[w] || w.length < 4 || /^\d+$/.test(w) || col.has(stem(w))) return w;
        const limit = w.length < 7 ? 1 : 2;
        let best = w, bestD = limit + 1;
        for (const term of vocab) {
          if (Math.abs(term.length - w.length) > limit || term[0] !== w[0]) continue;
          const d = osa(w, term, limit);
          if (d < bestD) { best = term; bestD = d; }
        }
        return best;
      }).join(' ');
    }

    const counts = arr => arr.reduce((m, t) => m.set(t, (m.get(t) || 0) + 1), new Map());

    function bm25(qtoks) {
      const scores = new Array(chunks.length).fill(0);
      for (const [t, qf] of counts(qtoks)) {
        const j = col.get(t);
        if (j === undefined) continue;
        const w = ix.idf[j] * (1 + Math.log(qf));
        for (let i = 0; i < chunks.length; i++) {
          const f = tf[i].get(j);
          if (f) scores[i] += w * f * (k1 + 1) / (f + k1 * (1 - b + b * chunks[i].len / ix.avgdl));
        }
      }
      return scores;
    }

    function lsa(qtoks) {
      const docs = ix.lsa.docs, dims = docs[0].length, q = new Array(dims).fill(0);
      for (const [t, f] of counts(qtoks)) {
        const j = col.get(t);
        if (j === undefined) continue;
        const w = (1 + Math.log(f)) * ix.idf[j], row = ix.lsa.terms[j];
        for (let d = 0; d < dims; d++) q[d] += w * row[d];
      }
      const norm = Math.sqrt(q.reduce((s, x) => s + x * x, 0));
      if (!norm) return new Array(chunks.length).fill(0);
      return docs.map(doc => doc.reduce((s, x, d) => s + x * q[d], 0) / norm);
    }

    function rank(scores) {
      const order = scores.map((_, i) => i).sort((x, y) => scores[y] - scores[x] || x - y);
      const r = new Array(scores.length);
      order.forEach((i, pos) => { r[i] = pos + 1; });
      return r;
    }

    function search(query, cfg, k = 8) {
      if (cfg.fuzzy) query = correct(query);
      const qtoks = queryTokens(query, cfg.expand);
      const bm = bm25(qtoks), ls = lsa(qtoks), n = chunks.length;
      let fused;
      if (cfg.mode === 'bm25') fused = bm;
      else if (cfg.mode === 'lsa') fused = ls;
      else if (cfg.fusion === 'rrf') {
        const rb = rank(bm), rl = rank(ls);
        fused = bm.map((s, i) => (s > 0 ? 1 / (RRF_K + rb[i]) : 0) + cfg.lsa_weight / (RRF_K + rl[i]));
      } else {
        const tb = Math.max(...bm) || 1, tl = Math.max(...ls) || 1;
        fused = bm.map((s, i) => s / tb + cfg.lsa_weight * Math.max(ls[i], 0) / tl);
      }
      if (cfg.lead_prior) fused = fused.map((f, i) => chunks[i].id.endsWith('#0') ? f * (1 + cfg.lead_prior) : f);
      return fused.map((_, i) => i).sort((x, y) => fused[y] - fused[x] || x - y).slice(0, k)
        .map(i => ({ chunk: chunks[i], score: fused[i], bm25: bm[i], lsa: ls[i] }));
    }

    const chunkTerms = c => new Set(Object.keys(c.tf).map(j => vocab[Number(j)]));

    function coverage(query, hits, fuzzy, top = 3) {
      const seen = new Set();
      hits.slice(0, top).forEach(h => chunkTerms(h.chunk).forEach(t => seen.add(t)));
      const ws = [...new Set(words(applyPhrases(fold(query))).filter(keep))];
      if (!ws.length) return 0;
      const hit = g => [...g].some(t => seen.has(t));
      let total = 0;
      for (const w of ws) {
        if (hit(queryGroups(w)[0])) total += 1;
        else if (fuzzy) {
          const fixed = correct(w), g = queryGroups(fixed);
          if (fixed !== w && g.length && hit(g[0])) total += 0.5;
        }
      }
      return total / ws.length;
    }

    const docsOf = hits => [...new Set(hits.map(h => h.chunk.doc))];

    function respond(question, cfg = ix.config) {
      const q = fold(question);
      if (EMERGENCY.test(q)) return { route: 'emergency', text: R.emergency_text, chunks: [], sources: [], note: '', docs: [], confidence: 1, hits: [] };
      if (DETAINED.test(q)) return { route: 'detained', text: R.detained_text, chunks: [], sources: [], note: '', docs: ['domestic-travel-ice', 'know-your-rights'], confidence: 1, hits: [] };
      if (GREETING.test(q) || !queryTokens(question, false).length) return { route: 'greeting', text: R.greeting_text, chunks: [], sources: [], note: '', docs: [], confidence: 1, hits: [] };

      const hits = search(question, cfg);
      const cover = coverage(question, hits, cfg.fuzzy);
      const topBm = Math.max(0, ...hits.slice(0, 3).map(h => h.bm25));
      const confidence = Math.round(Math.min(1, cover * Math.min(1, topBm / (2 * cfg.min_bm25))) * 1000) / 1000;
      if (topBm < cfg.min_bm25 || cover < cfg.min_coverage)
        return { route: 'fallback', text: R.fallback_text, chunks: [], sources: [], note: '', docs: docsOf(hits), confidence, hits };

      const best = hits[0], picked = [best.chunk];
      const same = hits.slice(1).filter(h => h.chunk.doc === best.chunk.doc && h.score >= 0.75 * best.score);
      if (same.length) picked.push(same[0].chunk);
      const other = hits.slice(1, 4).filter(h => h.chunk.doc !== best.chunk.doc && h.score >= 0.92 * best.score);
      if (other.length) picked.push(other[0].chunk);
      const sources = [], seen = new Set();
      for (const c of picked) if (!seen.has(c.doc)) { seen.add(c.doc); sources.push({ title: c.title, url: c.source, verified: c.verified }); }
      const note = picked.some(c => R.sensitive.includes(c.category)) ? R.advisor_note : '';
      return { route: 'answer', text: picked.map(c => c.text).join('\n\n'), chunks: picked, sources, note, docs: docsOf(hits), confidence, hits };
    }

    return { respond, search, correct, queryTokens, stem, fold };
  }

  if (typeof module !== 'undefined' && module.exports) module.exports = { createEngine };
  else root.CompassEngine = { createEngine };
})(typeof self !== 'undefined' ? self : this);
