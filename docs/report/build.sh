#!/usr/bin/env bash
# Concatenate the report fragments and render to PDF with headless Chrome.
set -euo pipefail
cd "$(dirname "$0")"
cat 00_cover.md 01_problem.md 02_data.md 03_classifier.md 04_latent.md 05_sequence.md \
    06_nlp.md 07_agent.md 08_limitations.md 09_appendix.md > _all.md
pandoc _all.md -f markdown -t html5 --standalone -o _body.html
python3 - <<'PY'
body = open('_body.html').read()
body = body.replace('src="figures/', 'src="../figures/')
start = body.find('<body')
body = body[start:]
css = open('style.css').read()
html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head>{body}</html>"""
open('_report.html','w').write(html)
PY
google-chrome --headless --disable-gpu --no-sandbox --no-pdf-header-footer \
  --print-to-pdf=../Sprints_Model_Evaluation_Report.pdf _report.html 2>/dev/null
echo "pages: $(pdfinfo ../Sprints_Model_Evaluation_Report.pdf | grep Pages)"
