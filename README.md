# vinodhini.dev

Personal portfolio of Vinodhini — software engineer building backend, data and AI systems in Python.

**Live site:** https://vinovj27.github.io/Portfolio/

Hand-written HTML and CSS with no framework: a dark home page with clickable experience and project cards, each opening its own detail page, and a responsive layout down to phone width.

## Featured projects

| Project | What it is | Stack |
|---|---|---|
| [Compass](compass) | Assistant for UMBC international students: hybrid retrieval, guardrails, cited answers, optional Claude mode. [Live demo](https://vinovj27.github.io/Portfolio/compass/) | Python, JavaScript |
| [Gauge](gauge) | Evaluation and regression harness for RAG assistants, with a CI gate. [Live report](https://vinovj27.github.io/Portfolio/gauge/report/) | Python |
| [Phishing Detection](phishing) | Power BI dashboard re-running a phishing ML study on 524,846 real emails, honestly evaluated | Power BI, DAX, Python |
| [PetRem](https://github.com/vinovj27/Petrem-app) | Full-stack pet vaccination and care reminder app | Python, JavaScript |

## Run locally

Open `index.html` in a browser, or serve the folder:

```bash
python -m http.server 8000
```

## Publish with GitHub Pages

To publish, open **Settings → Pages**, choose **Deploy from a branch**, branch `main`, folder `/ (root)`.

## Editing

- Home page content lives in `src/page.html`; detail pages live in `src/projects/` and `src/experience/`.
- Shared styles are in `assets/site.css`; card preview images are in `assets/thumbs/`.
- Project and experience pages are generated from the table in `tools/detail_pages.py`: edit it, then run `python tools/detail_pages.py && python tools/build_pages.py`.
- After editing `src/page.html`, run `python tools/build_pages.py` to regenerate `index.html`, `projects/` and `experience/`.
- Compass and Gauge live in `compass/` and `gauge/`; see their READMEs. After editing `compass/kb/`, run `python -m compass build` in `compass/`, then `python -m gauge --gate thresholds.json --report report` in `gauge/`.
- Replace `assets/vinodhini-round.jpg` to change the photo (square crop, about 720 px).
