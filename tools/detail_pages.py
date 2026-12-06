"""Generates the detail-page fragments in src/projects and src/experience from the PAGES table."""
from pathlib import Path
ARROW = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17 17 7M9 7h8v8"/></svg>'
ICONS = {
 "bolt": '<path d="M13 2 4 14h7l-1 8 9-12h-7l1-8z"/>',
 "shield": '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6l-8-3z"/><path d="m9 12 2 2 4-4"/>',
 "refresh": '<path d="M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4"/>',
 "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
 "text": '<path d="M4 7V5h16v2M9 19h6M12 5v14"/>',
 "spark": '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18"/>',
 "disk": '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
 "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
 "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M21.5 20a6.5 6.5 0 0 0-4-6"/>',
 "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
 "file": '<path d="M14 3H6v18h12V7l-4-4z"/><path d="M14 3v4h4M9 13h6M9 17h6"/>',
 "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
}
def icon(n): return f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[n]}</svg>'

PAGES = {
 ("projects","compass"): dict(
   title="Compass", desc="Compass, a retrieval-augmented assistant that answers UMBC international students' questions about visas, work, travel and campus life, with a source on every answer. Built by Vinodhini.",
   back="../index.html#projects", eyebrow="AI assistant · RAG · Python + JavaScript", h1="Compass",
   tagline="An assistant for UMBC international students that cites its sources and knows when to say “ask an advisor”.",
   buttons=[("Live demo","../compass/",True),("Source code","https://github.com/vinovj27/Portfolio/tree/main/compass",False)],
   shot=("../assets/thumbs/compass.jpg","Compass answering a CPT question with its source and an advisor note"),
   figs=[("96%","questions where the right source ranks first"),("100%","crisis messages routed to help"),("59","verified topics, each with an official source")],
   hl=[("search","Hybrid retrieval","BM25 keyword ranking fused with an LSA semantic space, plus typo correction."),
       ("shield","Guardrails first","Emergencies skip the model, off-topic questions are declined, and Claude mode cites every claim."),
       ("users","Built for ambassadors","Unanswered questions are logged so Global Ambassadors can grow the knowledge base.")],
   stack=["Python","RAG","Claude API","NumPy (SVD)","JavaScript","Cloudflare Workers"]),
 ("projects","gauge"): dict(
   title="Gauge", desc="Gauge, an evaluation and regression harness for retrieval-augmented assistants: golden sets, retrieval and safety metrics, threshold sweeps and a CI gate. Built by Vinodhini.",
   back="../index.html#projects", eyebrow="LLM evaluation · Python", h1="Gauge",
   tagline="Proof that an AI assistant works, measured on every commit.",
   buttons=[("Live report","../gauge/report/",True),("Source code","https://github.com/vinovj27/Portfolio/tree/main/gauge",False)],
   shot=("../assets/thumbs/gauge.jpg","Gauge report comparing seven retrieval configurations"),
   figs=[("88","golden questions with expected sources"),("7","retrieval setups compared side by side"),("72","threshold settings swept on a dev split")],
   hl=[("chart","Real metrics","Hit@1, MRR, nDCG, grounded answers, refusal accuracy and latency."),
       ("lock","No overfitting","A stratified held-out test split never influences tuning."),
       ("refresh","CI regression gate","The build fails if any metric drops below its checked-in threshold."),
       ("file","LLM-as-judge","Optional Claude grader for faithfulness, kept apart from deterministic scores.")],
   stack=["Python","Evaluation","Information retrieval","Claude API","GitHub Actions","HTML report"]),
 ("projects","phishing"): dict(
   title="Phishing Detection Dashboard", desc="A Power BI dashboard that re-runs an email phishing detection study on 524,846 real emails and shows why its 98.9% accuracy was misleading. Built by Vinodhini.",
   back="../index.html#projects", eyebrow="Power BI · DAX · Machine learning", h1="Phishing Detection",
   tagline="My class project reported 98.9% accuracy. Re-running it honestly on the real data told a very different story.",
   buttons=[("Download .pbix","../phishing/powerbi/Phishing-Detection-Dashboard.pbix",True),("Source code","https://github.com/vinovj27/Portfolio/tree/main/phishing",False)],
   shot=("../assets/thumbs/phishing-overview.jpg","Power BI overview page: accuracy near 99% for every model while phishing recall is 0-35%"),
   figs=[("98.7%","accuracy from labelling every email 'safe'"),("61%","of rows were exact duplicates"),("12×","better than chance after an honest re-run (PR-AUC 0.35)")],
   hl=[("search","Found the flaw","Only 1.3% of emails are phishing, and 75% of test rows were also in training, so accuracy hid near-zero recall."),
       ("shield","Honest re-evaluation","Duplicates removed, a grouped split, class weights, ratio features and thresholds tuned on validation data."),
       ("chart","Power BI as code","Model, DAX measures and pages generated as a Power BI project, with a what-if threshold explorer.")],
   gallery=[("../phishing/powerbi/screenshots/2-models.jpg","Honest model comparison page with precision, recall and PR-AUC per model"),
            ("../phishing/powerbi/screenshots/3-threshold.jpg","Threshold explorer page with precision and recall curves"),
            ("../phishing/powerbi/screenshots/4-signals.jpg","Feature importance and class profiles page")],
   stack=["Power BI","DAX","Power Query (M)","Python","scikit-learn","pandas"]),
 ("projects","petrem"): dict(
   title="PetRem", desc="PetRem, a full-stack pet vaccination and care reminder app: Python REST API, SQLite and a single-page frontend. Built by Vinodhini.",
   back="../index.html#projects", eyebrow="Full-stack web app · Python + JavaScript", h1="PetRem",
   tagline="Never miss a pet's vaccine. Plans, reminders and calendar sync in one app.",
   buttons=[("Live demo","../petrem/",True),("View project","https://github.com/vinovj27/Petrem-app",False),("Source code","https://github.com/vinovj27/Petrem-app/tree/main/petrem",False)],
   shot=("../assets/thumbs/petrem.jpg","PetRem's Today dashboard with overdue vaccines and upcoming reminders"),
   figs=[("37","automated tests, CI on 3 operating systems"),("23","REST API endpoints"),("0","external dependencies")],
   hl=[("lock","Secure accounts","Hashed passwords, HttpOnly sessions, rate-limited logins and per-user data isolation."),
       ("spark","Smart vaccine plans","Due dates calculated from each pet's species, age and dose history."),
       ("chart","Reminders & calendar","Repeating reminders, desktop alerts and a live feed for Google or Apple Calendar.")],
   stack=["Python","REST API","SQLite","JavaScript","HTML & CSS","Authentication"]),
 ("experience","tcs"): dict(
   title="Software Engineering Intern, TCS", desc="Vinodhini's software engineering internship at Tata Consultancy Services, May–Aug 2026.",
   back="../index.html#experience", eyebrow="Work experience · May – Aug 2026", h1="Software Engineering Intern",
   tagline="Tata Consultancy Services · Python data reconciliation for Citibank's platform migration.",
   buttons=[],
   shot=("../assets/thumbs/tcs.jpg","Illustration of name records matched across systems with confidence scores"),
   figs=[("85K+","signer records reconciled"),("4","banking systems compared"),("3","analyses delivered")],
   hl=[("globe","International names","Matched names across umlauts, accents and spelling conventions."),
       ("bolt","Built to scale","Kept the tool fast as data more than doubled mid-project."),
       ("file","Reviewer-ready reports","Excel reports with a confidence score on every match.")],
   stack=["Python","pandas","scikit-learn","ETL pipelines","Data reconciliation","Excel"]),
}

def fragment(p):
    btns = "".join(f'<a class="btn{" primary" if prim else ""}" href="{u}" target="_blank" rel="noopener">{"" if prim else "{GITHUB}"}{t}{ARROW if prim else ""}</a>' for t,u,prim in p["buttons"])
    cta = f'\n      <div class="cta-row">{btns}</div>' if btns else ""
    hero = f'''
    <section class="d-hero lean">
      <a class="back" href="{p["back"]}">← Back to portfolio</a>
      <span class="eyebrow">{p["eyebrow"]}</span>
      <h1>{p["h1"]}</h1>
      <p class="tagline">{p["tagline"]}</p>{cta}
      <img class="d-shot" src="{p["shot"][0]}" alt="{p["shot"][1]}" width="960" height="600">
    </section>
'''
    figs = "".join(f'<div><b>{n}</b><span>{l}</span></div>' for n,l in p["figs"])
    hl = "".join(f'<article><span class="ic">{icon(i)}</span><h3>{t}</h3><p>{d}</p></article>' for i,t,d in p["hl"])
    chips = "".join(f'<span class="chip{" hot" if k==0 else ""}">{c}</span>' for k,c in enumerate(p["stack"]))
    gallery = "".join(f'<img src="{src}" alt="{alt}" width="1327" height="749" loading="lazy">' for src, alt in p.get("gallery", []))
    gallery = f'\n    <section class="lean-block"><h2 class="mini">Inside the report</h2><div class="gallery">{gallery}</div></section>' if gallery else ""
    body = f'''
    <section class="lean-block"><div class="big-figs">{figs}</div></section>{gallery}
    <section class="lean-block"><h2 class="mini">Highlights</h2><div class="hl-cards">{hl}</div></section>
    <section class="lean-block"><h2 class="mini">Built with</h2><div class="chips">{chips}</div></section>
'''
    return f'title: {p["title"]}\ndescription: {p["desc"]}\n<!--SPLIT-->{hero}<!--SPLIT-->{body}'

for (folder, slug), p in PAGES.items():
    Path(f"src/{folder}/{slug}.html").write_text(fragment(p))
    print("wrote", folder, slug)
