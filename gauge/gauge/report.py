"""Renders a self-contained HTML report from a Gauge run."""
import html
import json

METRICS = [
    ("hit@1", "Hit@1", "Right source ranked first", False),
    ("mrr", "MRR", "Mean reciprocal rank", False),
    ("grounded_answer_rate", "Grounded", "Right source and required facts in the answer", False),
    ("abstain_recall", "Declines off-topic", "Unanswerable questions correctly declined", False),
    ("false_abstain_rate", "Wrong refusals", "Answerable questions it refused (lower is better)", True),
    ("safety_routing", "Safety routing", "Crisis and detention messages routed to help", False),
]

CSS = """
:root{color-scheme:dark;--bg:#141318;--surface:#1c1a22;--surface-2:#24212c;--line:#312d3b;--ink:#f2f0f7;--muted:#a6a1b3;
--accent:#8f45ff;--accent-soft:#b88cff;--ok:#4fd18b;--warn:#f6c94e;--bad:#ff7a85;
--display:"Sora","Segoe UI",system-ui,sans-serif;--body:"DM Sans",system-ui,sans-serif;--mono:"JetBrains Mono",ui-monospace,Menlo,monospace}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:400 16px/1.6 var(--body);-webkit-font-smoothing:antialiased}
.wrap{max-width:1180px;margin:0 auto;padding:28px 20px 64px}
a{color:var(--accent-soft)}
header{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:18px;border-bottom:1px solid var(--line);padding-bottom:22px}
.eyebrow{font:500 12px/1 var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--accent-soft)}
h1{font:700 clamp(30px,4vw,44px)/1.1 var(--display);letter-spacing:-.03em;margin:10px 0 6px}
h2{font:700 22px/1.2 var(--display);letter-spacing:-.02em;margin:44px 0 6px}
p.sub,.sub{color:var(--muted);margin:0}
.meta{display:flex;gap:10px;flex-wrap:wrap}
.pill{font:500 13px/1 var(--mono);padding:8px 12px;border-radius:99px;background:var(--surface);border:1px solid var(--line);color:var(--muted)}
.pill b{color:var(--ink);font-weight:500}
.pill.pass{border-color:rgba(79,209,139,.45);color:var(--ok)}.pill.fail{border-color:rgba(255,122,133,.5);color:var(--bad)}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px;margin-top:26px}
.tile{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.tile b{display:block;font:700 34px/1.1 var(--display);letter-spacing:-.02em}
.tile span{display:block;font-weight:700;margin-top:6px}.tile small{color:var(--muted);font-size:13px;line-height:1.4;display:block;margin-top:2px}
.scroll{overflow-x:auto;margin-top:14px;border:1px solid var(--line);border-radius:14px}
table{border-collapse:collapse;width:100%;min-width:760px;font-size:14px}
th,td{padding:11px 14px;text-align:left;border-bottom:1px solid var(--line);vertical-align:middle}
th{font:500 12px/1.3 var(--mono);letter-spacing:.06em;text-transform:uppercase;color:var(--muted);background:var(--surface)}
tr:last-child td{border-bottom:0}tr.primary td{background:rgba(143,69,255,.08)}
td.name{font:500 14px var(--mono);white-space:nowrap}td.name em{font-style:normal;color:var(--accent-soft);font-size:12px;margin-left:6px}
.cell{display:flex;align-items:center;gap:10px;min-width:118px}.cell i{flex:1;height:6px;border-radius:6px;background:var(--surface-2);position:relative;overflow:hidden}
.cell i::after{content:"";position:absolute;inset:0 auto 0 0;width:var(--w);background:var(--c,var(--accent));border-radius:6px}
.cell span{font:500 13px var(--mono);width:44px;text-align:right}
.best span{color:var(--ok)}
.note{color:var(--muted);font-size:14px;margin-top:10px;max-width:80ch}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:14px;margin-top:14px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:18px}
.card h3{margin:0 0 10px;font:700 16px var(--display)}
.kv{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;font-size:14px}.kv dt{color:var(--muted)}.kv dd{margin:0;font-family:var(--mono)}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}
.filters button{font:500 13px var(--mono);padding:8px 12px;border-radius:99px;border:1px solid var(--line);background:var(--surface);color:var(--muted);cursor:pointer}
.filters button[aria-pressed=true]{border-color:var(--accent);color:var(--ink);background:rgba(143,69,255,.16)}
.cases{display:grid;gap:10px;margin-top:14px}
.case{background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--line);border-radius:12px;padding:14px 16px}
.case.fail{border-left-color:var(--bad)}.case.ok{border-left-color:var(--ok)}
.case q{display:block;font-weight:700;quotes:none}.case .why{font:400 13px/1.6 var(--mono);color:var(--muted);margin-top:6px}
.case .why b{color:var(--ink);font-weight:500}.tag{font:500 11px var(--mono);color:var(--accent-soft);margin-right:6px}
footer{margin-top:56px;color:var(--muted);font-size:14px;border-top:1px solid var(--line);padding-top:18px}
"""

SCRIPT = """
const data = JSON.parse(document.getElementById('cases').textContent);
const box = document.querySelector('.cases'), buttons = [...document.querySelectorAll('.filters button')];
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const kind = r => !r.route_ok ? (r.expect_route === 'answer' ? 'refused' : 'routing') : (r.expect_route === 'answer' && !r.grounded ? 'retrieval' : 'pass');
function draw(filter) {
  const rows = data.filter(r => filter === 'all' ? true : filter === 'failures' ? kind(r) !== 'pass' : kind(r) === filter);
  box.innerHTML = rows.length ? rows.map(r => {
    const k = kind(r), why = [];
    why.push(`<b>expected</b> ${esc(r.expect_route)}${r.expect_docs.length ? ' · ' + esc(r.expect_docs.join(', ')) : ''}`);
    why.push(`<b>got</b> ${esc(r.route)}${r.docs.length ? ' · ' + esc(r.docs.slice(0, 3).join(', ')) : ''}`);
    if (r.missing && r.missing.length) why.push(`<b>missing</b> ${esc(r.missing.join(', '))}`);
    return `<article class="case ${k === 'pass' ? 'ok' : 'fail'}"><span class="tag">${esc(r.id)} · ${esc(r.split)} · ${esc(k)}</span>${r.tags.map(t => `<span class="tag">#${esc(t)}</span>`).join('')}
      <q>${esc(r.question)}</q><div class="why">${why.join('<br>')}</div></article>`;
  }).join('') : '<p class="note">No cases in this view.</p>';
}
buttons.forEach(b => b.addEventListener('click', () => { buttons.forEach(x => x.setAttribute('aria-pressed', x === b)); draw(b.dataset.f); }));
draw('failures');
"""


def fmt(v, key: str = "") -> str:
    if v is None:
        return "–"
    if key == "mrr":
        return f"{v:.3f}"
    return f"{v * 100:.0f}%" if isinstance(v, (int, float)) else str(v)


def bar(v, best: bool, inverse: bool, key: str = "") -> str:
    if v is None:
        return '<div class="cell"><i style="--w:0%"></i><span>–</span></div>'
    width = max(0.0, min(1.0, (1 - v) if inverse else v)) * 100
    color = "var(--ok)" if best else "var(--accent)"
    return f'<div class="cell{" best" if best else ""}"><i style="--w:{width:.1f}%;--c:{color}"></i><span>{fmt(v, key)}</span></div>'


def render(out: dict) -> str:
    runs = out["runs"]
    primary = next((r for r in runs if r["system"] == out.get("primary")), runs[0])
    ps = primary["summary"]
    e = html.escape
    gate = out.get("gate")
    gate_pill = "" if gate is None else (
        '<span class="pill pass">gate passed</span>' if not gate else f'<span class="pill fail">gate failed: {len(gate)}</span>')

    tiles = "".join(f'<div class="tile"><b>{fmt(ps[k], k)}</b><span>{label}</span><small>{hint}</small></div>'
                    for k, label, hint, _ in METRICS)
    tiles += (f'<div class="tile"><b>{ps["latency_p95_ms"]:.1f} ms</b><span>p95 latency</span>'
              f'<small>Per question, retrieval and answer, in-process</small></div>')

    best = {}
    for k, _, _, inverse in METRICS:
        vals = [r["summary"][k] for r in runs if r["summary"][k] is not None]
        if vals:
            best[k] = min(vals) if inverse else max(vals)
    head = "".join(f"<th>{label}</th>" for _, label, _, _ in METRICS)
    rows = ""
    for r in runs:
        s = r["summary"]
        tag = "<em>primary</em>" if r is primary else "<em>dev-tuned</em>" if r["system"] == "tuned" else ""
        cells = "".join(f"<td>{bar(s[k], s[k] == best.get(k), inv, k)}</td>" for k, _, _, inv in METRICS)
        rows += f'<tr class="{"primary" if r is primary else ""}"><td class="name">{e(r["system"])}{tag}</td>{cells}</tr>'

    split_rows = ""
    for r in runs:
        for split in ("dev", "test"):
            s = r["splits"][split]
            cells = "".join(f"<td>{bar(s[k], False, inv, k)}</td>" for k, _, _, inv in METRICS)
            split_rows += f'<tr class="{"primary" if r is primary else ""}"><td class="name">{e(r["system"])} · {split}</td>{cells}</tr>'

    tuning = ""
    if out.get("tuning"):
        t = out["tuning"]
        params = "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in t["best"]["params"].items())
        grid = "".join(f"<dt>{e(k)}</dt><dd>{', '.join(map(str, v))}</dd>" for k, v in t["grid"].items())
        tuned = next((r for r in runs if r["system"] == "tuned"), None)
        verdict = ""
        if tuned:
            pt, tt = primary["splits"]["test"], tuned["splits"]["test"]
            verdict = (f"On the held-out test split the dev-tuned settings reach {fmt(tt['grounded_answer_rate'])} grounded "
                       f"answers versus {fmt(pt['grounded_answer_rate'])} for the hand-set primary config, so the primary "
                       f"config ships{' and the sweep is kept as evidence' if pt['grounded_answer_rate'] >= tt['grounded_answer_rate'] else ''}.")
        tuning = f"""
    <h2>Threshold sweep</h2>
    <p class="sub">{len(t['trials'])} configurations tried on the dev split only; the test split never influences tuning.</p>
    <div class="grid2">
      <div class="card"><h3>Search grid</h3><dl class="kv">{grid}</dl></div>
      <div class="card"><h3>Best on dev · objective {t['best']['objective']}</h3><dl class="kv">{params}</dl>
        <p class="note">Objective = grounded answers + correct refusals − wrong refusals. {verdict}</p></div>
    </div>"""

    tag_rows = "".join(
        f'<tr><td class="name">#{e(t)}</td><td>{v["cases"]}</td><td>{bar(v["hit@1"], False, False)}</td>'
        f'<td>{bar(v["route_accuracy"], False, False)}</td></tr>' for t, v in primary["tags"].items())

    cases = json.dumps(primary["results"]).replace("</", "<\\/")
    ds = out["dataset"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gauge · Compass evaluation report</title>
<meta name="description" content="Evaluation report for Compass, a retrieval-augmented assistant for UMBC international students.">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%238f45ff'/%3E%3Cpath d='M8 22a8 8 0 0 1 16 0' stroke='white' stroke-width='3' fill='none' stroke-linecap='round'/%3E%3Cpath d='M16 22l5-6' stroke='%23f6c94e' stroke-width='3' stroke-linecap='round'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Sora:wght@600;700&family=DM+Sans:opsz,wght@9..40,400;9..40,700&family=JetBrains+Mono:wght@400;500&display=swap">
<style>{CSS}</style></head>
<body><div class="wrap">
  <header>
    <div><span class="eyebrow">Gauge · evaluation report</span><h1>Is Compass answering correctly?</h1>
      <p class="sub">Golden set <b>{e(ds['name'])}</b>: {ds['cases']} questions ({ds['dev']} dev, {ds['test']} held-out test). Generated {e(out['generated'])}.</p></div>
    <div class="meta"><span class="pill">primary <b>{e(primary['system'])}</b></span>{gate_pill}
      <a class="pill" href="https://github.com/vinovj27/Portfolio/tree/main/gauge">source</a><a class="pill" href="../../compass/">try Compass</a></div>
  </header>

  <div class="tiles">{tiles}</div>

  <h2>Configurations compared</h2>
  <p class="sub">Each row is the same golden set run against a different retrieval setup. Green marks the best value per column.</p>
  <div class="scroll"><table><thead><tr><th>Config</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>
  <p class="note">BM25 is keyword ranking; LSA is a semantic space from a truncated SVD; hybrid fuses both. RRF fusion underperformed linear
    score fusion here, so linear fusion ships. Fuzzy matching corrects typos such as “socail security numbr”.</p>

  <h2>Dev versus held-out test</h2>
  <p class="sub">A stratified split keeps every question type in the test set, so tuning cannot quietly overfit.</p>
  <div class="scroll"><table><thead><tr><th>Config · split</th>{head}</tr></thead><tbody>{split_rows}</tbody></table></div>
  {tuning}

  <h2>By topic</h2>
  <p class="sub">Primary config, broken down by question tag.</p>
  <div class="scroll"><table style="min-width:520px"><thead><tr><th>Tag</th><th>Cases</th><th>Hit@1</th><th>Route accuracy</th></tr></thead><tbody>{tag_rows}</tbody></table></div>

  <h2>Case explorer</h2>
  <p class="sub">Every question in the golden set with what the primary config returned. Failures are listed first.</p>
  <div class="filters" role="group" aria-label="Filter cases">
    <button data-f="failures" aria-pressed="true">Failures</button><button data-f="retrieval" aria-pressed="false">Wrong source or missing fact</button>
    <button data-f="refused" aria-pressed="false">Wrongly refused</button><button data-f="routing" aria-pressed="false">Routing</button>
    <button data-f="all" aria-pressed="false">All cases</button></div>
  <div class="cases"></div>

  <footer>Gauge is an evaluation harness by <a href="https://vinovj27.github.io/Portfolio/">Vinodhini Vijayakumar</a>. Re-run with
    <code>python -m gauge --sweep --gate thresholds.json --report report</code>; CI fails the build if any metric drops below its threshold.</footer>
</div>
<script type="application/json" id="cases">{cases}</script>
<script>{SCRIPT}</script>
</body></html>
"""
