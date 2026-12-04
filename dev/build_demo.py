"""Developer script: build the demo dataset shipped with the package.

  LLM_API_KEY=... python dev/build_demo.py --base-url https://api.openai.com/v1 --model gpt-4.1-mini

1. typesets each fictional resume in dev/demo_resumes.py as a PDF
2. runs the real pipeline (rubric generation + per-resume extraction) against an LLM
3. writes everything to src/shortlist_desk/demo_data/ so `shortlist-desk --demo` works offline with real model output
"""
import argparse
import json
import pathlib
import shutil
import sys
import tempfile

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "dev"))
import demo_resumes as D  # noqa: E402
from shortlist_desk import resumes  # noqa: E402
from shortlist_desk.core import Workspace  # noqa: E402

OUT = ROOT / "src" / "shortlist_desk" / "demo_data"
INK, MUTE, ACC = HexColor("#1c1c1a"), HexColor("#6b6b66"), HexColor("#1f3a8a")
S = {
    "name": ParagraphStyle("n", fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=INK),
    "title": ParagraphStyle("t", fontName="Helvetica", fontSize=10.5, leading=14, textColor=ACC),
    "contact": ParagraphStyle("c", fontName="Helvetica", fontSize=8.5, leading=12, textColor=MUTE),
    "h": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=ACC, spaceBefore=9, spaceAfter=3),
    "body": ParagraphStyle("b", fontName="Helvetica", fontSize=9, leading=12.4, textColor=INK),
    "role": ParagraphStyle("r", fontName="Helvetica-Bold", fontSize=9.6, leading=12.5, textColor=INK),
    "bullet": ParagraphStyle("bl", fontName="Helvetica", fontSize=9, leading=12.2, textColor=INK, leftIndent=10, bulletIndent=0),
    "date": ParagraphStyle("d", fontName="Helvetica", fontSize=8.8, leading=12.5, textColor=MUTE, alignment=2),
    "hidden": ParagraphStyle("x", fontName="Helvetica", fontSize=1, leading=1.2, textColor=white),
}


def pdf(r, path):
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=46, rightMargin=46, topMargin=40, bottomMargin=40,
                            title=f"{r['name']} – Resume", author=r["name"])
    slug = r["name"].lower().replace(" ", ".")
    f = [Paragraph(r["name"], S["name"]), Paragraph(r["title"], S["title"]),
         Paragraph(f"{r['city']}, India &nbsp;·&nbsp; {slug}@example.com &nbsp;·&nbsp; +91 98XXX XXXXX &nbsp;·&nbsp; linkedin.com/in/{slug.replace('.', '-')}-demo", S["contact"]),
         Spacer(1, 4), Paragraph("SUMMARY", S["h"]), Paragraph(r["summary"], S["body"]), Paragraph("EXPERIENCE", S["h"])]
    w = A4[0] - 92
    for comp, role, dates, bullets in r["exp"]:
        t = Table([[Paragraph(f"{role} · <font color='#1f3a8a'>{comp}</font>", S["role"]), Paragraph(dates, S["date"])]], colWidths=[w * .76, w * .24])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                               ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
        f.append(t)
        f += [Paragraph(b, S["bullet"], bulletText="•") for b in bullets]
    f.append(Paragraph("EDUCATION", S["h"]))
    for deg, school, dates, note in r["edu"]:
        t = Table([[Paragraph(f"<b>{deg}</b>, {school}" + (f" <font color='#6b6b66'>· {note}</font>" if note else ""), S["body"]), Paragraph(dates, S["date"])]],
                  colWidths=[w * .76, w * .24])
        t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 2)]))
        f.append(t)
    f += [Paragraph("SKILLS & LANGUAGES", S["h"]), Paragraph(r["skills"], S["body"])]
    if r.get("hidden"):
        f += [Spacer(1, 30), Paragraph(r["hidden"], S["hidden"])]  # white 1pt text, as real injection attempts do
    doc.build(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--key-header", default="Authorization")
    ap.add_argument("--extra-body", default="{}")
    a = ap.parse_args()

    shutil.rmtree(OUT, ignore_errors=True)
    (OUT / "resumes").mkdir(parents=True)
    (OUT / "extract").mkdir()
    ws = Workspace(pathlib.Path(tempfile.mkdtemp()))
    ws.save_settings({"llm": {"preset": "custom", "base_url": a.base_url, "model": a.model, "key_header": a.key_header,
                              "extra_body": json.loads(a.extra_body)}, "concurrency": 4})
    p = ws.create_project(f"Demo · {D.ROLE}", [{"id": "demo-job", "title": D.ROLE}])
    p.update(job_description=D.JD)
    rubric = p.generate_rubric(D.CRITERIA)
    p.update(rubric=rubric, criteria=D.CRITERIA)
    print(f"rubric: {len(rubric)} signals")
    cands = []
    for i, r in enumerate(D.R):
        dest = OUT / "resumes" / f"{r['id']}.pdf"
        pdf(r, dest)
        shutil.copy(dest, ws.root / "files" / dest.name)
        (ws.root / "files" / f"{r['id']}.txt").write_text(resumes.text_of(dest))
        cands.append({"id": r["id"], "name": r["name"], "headline": r["title"], "location": f"{r['city']}, India",
                      "applied": f"2026-11-{3 + i:02d}"})
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(4) as ex:
        for c, x in zip(cands, ex.map(p.extract_one, cands)):
            (OUT / "extract" / f"{c['id']}.json").write_text(json.dumps(x, indent=1))
            print(f"  {c['name']:<18} {sum(v['value'] for v in x['signals'].values()):>2} signals  {x['injection'][:50]}")
    (OUT / "project.json").write_text(json.dumps({"role": D.ROLE, "criteria": D.CRITERIA, "job_description": D.JD,
                                                  "rubric": rubric, "candidates": cands}, indent=1))
    shutil.rmtree(ws.root)


if __name__ == "__main__":
    main()
