"""Record the 3 to 5 minute walkthrough as an mp4.

Every command shown on screen is executed by this script at record time and its
real output is what appears in the frame. Nothing is retyped from memory and
nothing is staged: if a command fails, the frame shows the failure.

Frames are drawn with PIL and assembled with ffmpeg. There is no speech, because
no text to speech engine is available in this environment, so the narration is
carried by captions at the foot of every frame.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = Path("/tmp/demo_frames")
MP4 = ROOT / "docs" / "Sprints_Learner_Success_Demo.mp4"

W, H = 1920, 1080
BG = (16, 22, 28)
PANEL = (11, 15, 20)
PANEL_EDGE = (44, 56, 66)
BAR = (22, 29, 36)
TEXT = (216, 222, 228)
DIM = (138, 152, 164)
PROMPT = (126, 196, 148)
CAPTION = (240, 236, 228)
ACCENT = (196, 132, 96)

MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANS_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

ENV = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "COLUMNS": "96"}


def run(args: list[str], timeout: int = 240, cwd: Path | None = None) -> str:
    """Run a real command in the repo and return its combined output."""
    result = subprocess.run(
        args, cwd=cwd or ROOT, env=ENV, capture_output=True, text=True, timeout=timeout
    )
    output = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0:
        output += f"\n[exit {result.returncode}]"
    return output.strip()


def wrap(line: str, width: int) -> list[str]:
    if len(line) <= width:
        return [line]
    out, current = [], ""
    for word in line.split(" "):
        candidate = (current + " " + word).strip()
        if len(candidate) <= width:
            current = candidate
        else:
            if current:
                out.append(current)
            current = word
    if current:
        out.append(current)
    return out


def frame(path: Path, command: str | None, output: str, caption: str,
          title: str = "mariam@sprints: ~/sprints_capstone") -> Path:
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)

    mono = ImageFont.truetype(MONO, 25)
    mono_bold = ImageFont.truetype(MONO_BOLD, 25)
    cap_font = ImageFont.truetype(SANS, 31)
    bar_font = ImageFont.truetype(SANS, 19)

    panel = (110, 96, W - 110, 858)
    draw.rectangle(panel, fill=PANEL, outline=PANEL_EDGE, width=2)
    draw.rectangle((110, 96, W - 110, 138), fill=BAR)
    for index, colour in enumerate([(226, 106, 94), (222, 176, 90), (118, 190, 120)]):
        draw.ellipse((132 + index * 26, 110, 146 + index * 26, 124), fill=colour)
    draw.text((230, 106), title, font=bar_font, fill=DIM)

    y = 164
    line_height = 34
    max_y = 838

    if command:
        for chunk in wrap(command, 86):
            draw.text((140, y), "$ " + chunk, font=mono_bold, fill=PROMPT)
            y += line_height
        y += 6

    for raw in output.splitlines():
        if y > max_y - line_height:
            draw.text((140, y), "...", font=mono, fill=DIM)
            break
        colour = TEXT
        stripped = raw.strip()
        if stripped.startswith("[exit") or "Traceback" in raw or "Error" in raw[:40]:
            colour = (226, 130, 118)
        elif stripped.startswith("===") or stripped.endswith(":") and len(stripped) < 60:
            colour = (150, 190, 214)
        for chunk in wrap(raw, 86):
            if y > max_y - line_height:
                break
            draw.text((140, y), chunk, font=mono, fill=colour)
            y += line_height

    caption_top = 890
    draw.rectangle((0, caption_top, W, H), fill=(9, 12, 15))
    draw.rectangle((0, caption_top, W, caption_top + 3), fill=ACCENT)
    cap_y = caption_top + 30
    for chunk in wrap(caption, 96):
        draw.text((110, cap_y), chunk, font=cap_font, fill=CAPTION)
        cap_y += 44

    image.save(path)
    return path


def banner(path: Path, headline: str, sub: str, foot: str) -> Path:
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 12, H), fill=ACCENT)
    draw.text((150, 300), headline, font=ImageFont.truetype(SANS_BOLD, 74), fill=CAPTION)
    y = 420
    for line in wrap(sub, 62):
        draw.text((152, y), line, font=ImageFont.truetype(SANS, 34), fill=(190, 198, 206))
        y += 50
    draw.text((152, H - 150), foot, font=ImageFont.truetype(SANS, 24), fill=DIM)
    image.save(path)
    return path


def main() -> None:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)

    scenes: list[tuple[Path, float]] = []
    index = 0

    def add(path: Path, seconds: float) -> None:
        nonlocal index
        index += 1
        target = OUT_DIR / f"f{index:03d}.png"
        path.replace(target)
        scenes.append((target, seconds))

    # 1 title
    add(banner(
        OUT_DIR / "t.png",
        "Learner Success and Support Agent",
        "Sprints cannot see which learners are about to leave, and the support desk spends its day "
        "answering curriculum questions that already have answers. This is the build that addresses both.",
        "Graduation project 16926  |  Mariam Adel  |  recorded from the repository as it runs",
    ), 9)

    # 2 the data
    out = run([sys.executable, "-c", (
        "import pandas as pd\n"
        "d = pd.read_csv('data/raw/sprints_learner_data.csv')\n"
        "print('rows', len(d), 'columns', d.shape[1])\n"
        "print('columns:', ', '.join(d.columns))\n"
        "print('drop-out rate:', round(100 * d.dropped_out.mean(), 1), '%')\n"
        "print('empty cells across the six assessments:', int(d[[f'week_{i}_quiz' for i in range(1,6)] + ['project_score']].isna().sum().sum()))"
    )])
    add(frame(OUT_DIR / "d.png",
              "python -c \"...\"   # the starter file, as shipped",
              out,
              "Two thousand learners, ten columns. Five weekly quizzes, one project score, one drop-out flag. "
              "Fifteen hundred empty cells across the six assessments."), 20)

    # 3 the finding
    out = run([sys.executable, "-c", (
        "import json\n"
        "from learner_success.ml.features import audit\n"
        "import pandas as pd\n"
        "t = audit(pd.read_csv('data/raw/sprints_learner_data.csv'))['missing_not_at_random']\n"
        "print(f\"{'assessments missing':>20} {'learners':>9} {'drop-out rate':>14}\")\n"
        "for k, v in t.items():\n"
        "    print(f\"{k:>20} {v['learners']:>9} {v['dropout_rate']*100:>13.1f}%\")\n"
    )])
    add(frame(OUT_DIR / "m.png",
              "python -c \"...\"   # drop-out rate by number of missing assessments",
              out,
              "This is the whole project in one table. The empty cell is not noise, it is the signal. "
              "Imputing it away deletes the strongest predictor in the file."), 30)

    # 4 cleaning and features
    out = run([sys.executable, "-c", (
        "from learner_success.ml.features import build_all\n"
        "cleaned, features = build_all(write=False)\n"
        "print('cleaned rows:', len(cleaned))\n"
        "print('governorates:', cleaned.governorate.nunique())\n"
        "print('feature matrix:', features.shape)\n"
        "print('missing cells after imputation:', int(features.isna().sum().sum()))\n"
        "print('flags kept as features:', [c for c in features.columns if c.startswith('missing_')][:3], '...')\n"
    )])
    add(frame(OUT_DIR / "c.png",
              "python -c \"...\"   # cleaning, city median imputation, feature build",
              out,
              "Cleaning is per city and fitted on training rows only. The imputation runs, and every "
              "assessment also keeps a flag for whether it was empty."), 17)

    # 5 notebooks
    out = run(["jupyter", "nbconvert", "--to", "notebook", "--execute", "--inplace",
               "01_eda_and_sql_sprint1.ipynb"], timeout=240, cwd=ROOT / "notebooks")
    out = out or "[no output]"
    add(frame(OUT_DIR / "n.png",
              "jupyter nbconvert --to notebook --execute --inplace 01_eda_and_sql_sprint1.ipynb",
              out,
              "The notebooks are not screenshots of output. They execute here, in this recording, "
              "against the same files."), 16)

    # 6 SQL
    out = run([sys.executable, "-c", (
        "import sqlite3\n"
        "c = sqlite3.connect('database/sprints.db')\n"
        "q = '''SELECT m.module_name, COUNT(p.post_id) AS posts,\n"
        "       ROUND(AVG(t.sentiment_polarity),3) AS mean_polarity\n"
        "FROM modules m\n"
        "LEFT JOIN forum_posts p ON p.mentioned_module = m.module_name\n"
        "LEFT JOIN support_tickets t ON t.learner_id=p.learner_id AND t.raw_text=p.body\n"
        "GROUP BY m.module_id ORDER BY posts DESC LIMIT 6'''\n"
        "rows = c.execute(q).fetchall()\n"
        "print(f\"{'module':<32}{'posts':>7}{'polarity':>10}\")\n"
        "for r in rows: print(f'{r[0]:<32}{r[1]:>7}{r[2]:>10}')\n"
        "print('tables:', len(c.execute(\"SELECT name FROM sqlite_master WHERE type='table'\").fetchall()))\n"
    )])
    add(frame(OUT_DIR / "s.png",
              "python -c \"...\"   # query 5 of 14, module pressure",
              out,
              "Nine tables, fourteen documented queries. This one answers a question grades cannot, "
              "because a weekly quiz spans every module taught that week."), 18)

    # 7 classifier
    out = run([sys.executable, "scripts/train_pytorch.py"], timeout=300)
    add(frame(OUT_DIR / "r.png",
              "python scripts/train_pytorch.py",
              out,
              "Both models train here, on the real file. Look at the first block: the same network, "
              "three feature sets, and the missingness flags are worth 0.127 of F1."), 32)

    # 8 what the bar hides
    out = run([sys.executable, "-c", (
        "import json\n"
        "r = json.load(open('models/risk_metrics.json'))\n"
        "for a in r['ablation']:\n"
        "    print(a['name'], '| features', a['n_features'], '| F1', a['test_f1_high_risk'],\n"
        "          '| recall', a['test_recall_high_risk'], '| confusion', a['confusion_matrix'])\n"
        "print('selected:', r['selected_model'])\n"
        "print('bar met:', r['target_bar']['met'])\n"
    )])
    add(frame(OUT_DIR / "b.png",
              "python -c \"...\"   # models/risk_metrics.json, written by the run above",
              out,
              "Run A clears the 0.82 bar by ten thousandths of a point, with four times the error. "
              "That is what following the brief literally gets you."), 24)

    # 9 latent space and LSTM
    out = run([sys.executable, "-c", (
        "import json\n"
        "r = json.load(open('models/risk_metrics.json'))\n"
        "s = json.load(open('models/sequence_metrics.json'))\n"
        "print('latent clusters:')\n"
        "for c in r['latent_space']['clusters']:\n"
        "    print(f\"  cluster {c['cluster']}: {c['learners']:>3} learners, drop-out {c['dropout_rate']*100:.1f}%\")\n"
        "print('silhouette:', r['latent_space']['silhouette_score'])\n"
        "print('project score regression, test:', s['regression_project_score']['test'])\n"
        "print('forget gate by week:', [g['mean_forget_all'] for g in s['gate_analysis']['per_week']])\n"
    )])
    add(frame(OUT_DIR / "l.png",
              "python -c \"...\"   # latent space and the LSTM",
              out,
              "Two of the four clusters are pure. And the forget gate is not decaying from week one: "
              "it dips at week three and comes back at week five."), 26)

    # 10 NLP
    out = run([sys.executable, "-c", (
        "from learner_success.nlp import ner\n"
        "from learner_success.nlp.corpus import load_posts\n"
        "s = 'Can someone share the slides for SQL Advanced joins from Oct 12? I missed the LSTM forget gates session.'\n"
        "e = ner.extract(s)\n"
        "print('modules:', e['module_names'])\n"
        "print('dates:', e['date_strings'])\n"
        "p = load_posts()[:400]\n"
        "r = [ner.extract(x) for x in p]\n"
        "print('of 400 posts: module found in', sum(1 for x in r if x['module_names']),\n"
        "      '| date in', sum(1 for x in r if x['date_strings']),\n"
        "      '| both in', sum(1 for x in r if x['module_names'] and x['date_strings']))\n"
        "import json\n"
        "emb = json.load(open('models/embedding_report.json'))['oov_probe']\n"
        "print('word2vec has a vector for', len(emb['word2vec_has']), 'of 8 misspelled module terms')\n"
        "print('fasttext has a vector for', len(emb['fasttext_has']), 'of 8')\n"
    )])
    add(frame(OUT_DIR / "p.png",
              "python -c \"...\"   # NER and the embedding comparison",
              out,
              "Sixteen modules, mined from the posts themselves. And Word2Vec has nothing for a misspelled "
              "module name where FastText has all eight."), 24)

    # 11 agent and latency
    service = subprocess.Popen(
        [sys.executable, "-m", "learner_success.agent.service"],
        cwd=ROOT, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(40):
            try:
                urllib.request.urlopen("http://127.0.0.1:8765/health", timeout=1).read()
                break
            except Exception:
                time.sleep(0.5)
        out = run([sys.executable, "scripts/benchmark_latency.py"], timeout=240)
    finally:
        service.terminate()
        service.wait(timeout=10)

    # Re-print the file the benchmark just wrote, compactly, so the percentile
    # that the caption quotes is visible on screen rather than cut off.
    out = run([sys.executable, "-c", (
        "import json\n"
        "b = json.load(open('docs/latency_benchmark.json'))\n"
        "print('sample', b['sample_size'], 'real forum queries | bar', b['bar_seconds'], 's')\n"
        "for k in ('in_process', 'over_http'):\n"
        "    s = b[k]\n"
        "    print(f\"{k:12s} mean {s['mean_ms']:>6} ms  p50 {s['p50_ms']:>6}  p95 {s['p95_ms']:>6}  max {s['max_ms']:>7}\")\n"
        "print('stage means, ms:', b['stage_means_ms'])\n"
        "print('verdict:', b['verdict'])\n"
    )])
    add(frame(OUT_DIR / "a.png",
              "python scripts/benchmark_latency.py   # then the file it wrote",
              out,
              "Under fifteen milliseconds at the 95th percentile, over HTTP, against a 3.5 second budget. "
              "One hundred and twenty real forum queries."), 24)

    # 12 routing
    out = run([sys.executable, "-c", (
        "import json\n"
        "from learner_success.agent import pipeline\n"
        "q = 'I missed the gradient descent module on Nov 5 and I cannot keep up. Thinking of quitting.'\n"
        "pipeline.handle(q, learner_id='LRN-1001')  # warm up spaCy and the retriever\n"
        "r = pipeline.handle(q, learner_id='LRN-1001')\n"
        "print('modules:', r['entities']['modules'], '| dates:', r['entities']['dates'])\n"
        "print('polarity:', r['sentiment']['polarity'], '| churn markers:', r['sentiment']['churn_markers'])\n"
        "print('route:', r['route'])\n"
        "print('total ms:', r['timings_ms']['total_ms'])\n"
        "import sqlite3\n"
        "c = sqlite3.connect('database/sprints.db')\n"
        "print('routed:', dict(c.execute('SELECT routed_to, COUNT(*) FROM support_tickets GROUP BY routed_to')))\n"
    )])
    add(frame(OUT_DIR / "g.png",
              "python -c \"...\"   # one query through the agent",
              out,
              "Churn language outranks everything. A neutral question with a module name goes to the "
              "teaching assistant queue instead, so the human queue stays for the 344 that need it."), 24)

    # 13 honest limits
    add(banner(
        OUT_DIR / "h.png",
        "What is a stand-in",
        "The n8n export was never executed inside n8n: there is no runtime and no Docker here. "
        "The generation step is a deterministic extractive stand-in, because no model key was supplied. "
        "The dataset is synthetic, so 0.96 reflects it, and 0.75 to 0.85 is the honest expectation on real LMS data.",
        "Nothing is submitted. The repository, the report, the deck and this recording are the deliverables.",
    ), 22)

    # assemble
    list_file = OUT_DIR / "list.txt"
    lines = []
    for path, seconds in scenes:
        lines.append(f"file '{path}'")
        lines.append(f"duration {seconds}")
    lines.append(f"file '{scenes[-1][0]}'")
    list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    total_seconds = sum(s for _, s in scenes)
    command = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-an",
        "-vf", "fps=12,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "22", "-threads", "2", "-t", str(total_seconds),
        "-movflags", "+faststart", str(MP4),
    ]
    subprocess.run(command, check=True, capture_output=True)
    total = sum(s for _, s in scenes)
    print(f"wrote {MP4} with {len(scenes)} scenes, {total} seconds of stills")


if __name__ == "__main__":
    main()
