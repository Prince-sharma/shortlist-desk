"""Seed a workspace with the fictional demo project (shipped in demo_data/, scored by a real LLM run)
so anyone can try the app without Ashby or LLM keys."""
from __future__ import annotations

import json
import shutil
from importlib import resources as ir

from . import resumes
from .core import Workspace, _write_json

SLUG = "demo-senior-product-manager"


def seed(ws: Workspace) -> str:
    # replace demo projects from older versions (only projects marked demo=True are touched)
    for pj in (ws.root / "projects").glob("*/project.json"):
        try:
            old = json.loads(pj.read_text())
        except Exception:
            continue
        if old.get("demo") and pj.parent.name != SLUG:
            shutil.rmtree(pj.parent)
    if (ws.root / "projects" / SLUG / "project.json").exists():
        return SLUG
    src = ir.files("shortlist_desk") / "demo_data"
    meta = json.loads((src / "project.json").read_text())
    p = ws.create_project(f"Demo · {meta['role']}", [{"id": "demo-job", "title": meta["role"]}])
    if p.dir.name != SLUG:
        p.dir.rename(p.dir.parent / SLUG)
        p = ws.project(SLUG)
    plan = "demo-plan"
    stages = [{"id": "st-review", "title": "Application Review", "order": 1, "plan_id": plan},
              {"id": "st-screen", "title": "Hiring Manager Screen", "order": 2, "plan_id": plan},
              {"id": "st-onsite", "title": "Product Interview", "order": 3, "plan_id": plan}]
    cfg = p.cfg
    cfg.update(slug=SLUG, criteria=meta["criteria"], job_description=meta["job_description"], rubric=meta["rubric"],
               stages=stages, advance_stage=stages[1], demo=True)
    _write_json(p.dir / "project.json", cfg)
    h = p.rubric_hash()
    cands = []
    for c in meta["candidates"]:
        pdf = ws.root / "files" / f"{c['id']}.pdf"
        with ir.as_file(src / "resumes" / f"{c['id']}.pdf") as f:
            shutil.copy(f, pdf)
        (ws.root / "files" / f"{c['id']}.txt").write_text(resumes.text_of(pdf))
        x = json.loads((src / "extract" / f"{c['id']}.json").read_text())
        x["rubric"] = h
        _write_json(p.dir / "extract" / f"{c['id']}.json", x)
        cands.append({"id": c["id"], "name": c["name"], "headline": c["headline"], "location": c["location"],
                      "profile_url": "", "linkedin": "", "resume": pdf.name, "pages": resumes.page_count(pdf),
                      "apps": [{"id": f"app-{c['id']}", "job": meta["role"], "job_id": "demo-job", "status": "Active",
                                "stage": "Application Review", "stage_id": "st-review", "stage_order": 1, "plan_id": plan,
                                "applied": c["applied"]}]})
    _write_json(p.dir / "candidates.json", cands)
    return SLUG


def is_demo(project) -> bool:
    return bool(project.cfg.get("demo"))
