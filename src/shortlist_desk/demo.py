"""Seed a workspace with a fictional project so anyone can try the app without Ashby or LLM keys."""
from __future__ import annotations

import json
import random

from .core import Workspace, _write_json

RUBRIC = [
    {"key": "distributed_systems", "label": "Distributed systems", "weight": 3, "required": False,
     "description": "Built or operated large-scale distributed services (queues, consensus, sharding, high-throughput APIs)."},
    {"key": "python_or_go", "label": "Python / Go depth", "weight": 2, "required": False,
     "description": "Several years writing production Python or Go."},
    {"key": "startup_experience", "label": "Startup experience", "weight": 2, "required": False,
     "description": "Full-time at an early or growth-stage startup."},
    {"key": "led_team", "label": "Led a team", "weight": 2, "required": False,
     "description": "Tech lead or engineering manager for 3+ engineers."},
    {"key": "cloud_infra", "label": "Cloud infrastructure", "weight": 1, "required": False,
     "description": "Hands-on AWS/GCP/Azure, Kubernetes, Terraform."},
    {"key": "open_source", "label": "Open source", "weight": 1, "required": False,
     "description": "Maintainer of or significant contributor to open-source projects."},
    {"key": "customer_facing", "label": "Customer facing", "weight": 1, "required": False,
     "description": "Worked directly with customers: solutions engineering, onboarding, support escalations."},
    {"key": "strong_academics", "label": "Strong academics", "weight": 1, "required": False,
     "description": "Top CS programme, high GPA, competitive programming medals or publications."},
]
FIRST = ["Avery", "Jordan", "Riley", "Morgan", "Casey", "Quinn", "Rowan", "Sage", "Emerson", "Finley", "Harper", "Kai", "Logan",
         "Parker", "Reese", "Skyler", "Tatum", "Blake", "Drew", "Elliot", "Hayden", "Jules", "Lane", "Marlow", "Nico", "Oakley"]
LAST = ["Example", "Sample", "Demo", "Placeholder", "Testwell", "Mockford", "Fakesley", "Specimen", "Prototype", "Draftman"]
COS = {"startup": ["Northwind Labs (Series B)", "Lumen Analytics (seed)", "Quanta Payments (Series A)"],
       "big": ["Contoso Cloud", "Globex Systems", "Initech"], "services": ["Umbrella IT Services", "Hooli Consulting"]}
SCHOOLS = ["State Tech University", "Metro College of Engineering", "Northern Institute of Technology (top-10 CS)", "City University"]
LINES = {
    "distributed_systems": "Designed a sharded event pipeline handling 2M msgs/sec on Kafka; owned consensus-based leader election.",
    "python_or_go": "6 years of production Go and Python; wrote the core billing service in Go.",
    "startup_experience": "Joined {startup} as engineer #9; shipped the v1 platform to first 50 customers.",
    "led_team": "Tech lead for a team of 5 engineers; ran hiring loops and quarterly planning.",
    "cloud_infra": "Migrated workloads to Kubernetes on AWS with Terraform; cut infra cost 30%.",
    "open_source": "Maintainer of an open-source rate-limiting library (2k GitHub stars).",
    "customer_facing": "Partnered with solutions team on enterprise onboardings; handled escalations with customer CTOs.",
    "strong_academics": "GPA 3.9/4.0; ICPC regional medalist; one systems paper at a workshop.",
}


def seed(ws: Workspace) -> str:
    if (ws.root / "projects" / "demo-backend-engineer").exists():
        return "demo-backend-engineer"
    rnd = random.Random(7)
    p = ws.create_project("Demo · Backend Engineer", [{"id": "demo-job", "title": "Senior Backend Engineer"}])
    plan = "demo-plan"
    stages = [{"id": "st-review", "title": "Application Review", "order": 1, "plan_id": plan},
              {"id": "st-screen", "title": "Recruiter Screen", "order": 2, "plan_id": plan},
              {"id": "st-onsite", "title": "Onsite", "order": 3, "plan_id": plan}]
    cfg = p.cfg
    cfg.update(criteria="Strong distributed-systems engineers who can lead; startup experience is a big plus; Python or Go.",
               job_description="Senior Backend Engineer. Build and scale our event platform. Go/Python, Kafka, Kubernetes on AWS.",
               rubric=RUBRIC, stages=stages, advance_stage=stages[1], demo=True)
    _write_json(p.dir / "project.json", cfg)
    h = p.rubric_hash()
    cands = []
    for i in range(40):
        cid = f"demo-{i:03d}"
        name = f"{FIRST[i % len(FIRST)]} {LAST[(i * 7) % len(LAST)]}"
        k = rnd.random()
        on = [s["key"] for s in RUBRIC if rnd.random() < (0.25 + 0.5 * k)]
        startup = rnd.choice(COS["startup"])
        cur = startup if "startup_experience" in on else rnd.choice(COS["big"] + COS["services"])
        yoe = round(1 + 11 * rnd.random(), 1)
        school = SCHOOLS[2] if "strong_academics" in on else rnd.choice(SCHOOLS)
        role = ("Staff Engineer" if yoe > 8 else "Senior Engineer" if yoe > 4 else "Software Engineer") + f" @ {cur}"
        bullets = [LINES[s].format(startup=startup) for s in on] or ["Maintained internal CRUD tools and reports."]
        text = (f"{name}\nFictional demo candidate · {rnd.choice(['Berlin', 'Austin', 'Toronto', 'Bangalore', 'Remote'])}\n\n"
                f"EXPERIENCE\n{role} ({yoe} years total)\n" + "\n".join("• " + b for b in bullets) +
                f"\n\nEDUCATION\nB.S. Computer Science, {school}\n")
        (ws.root / "files" / f"{cid}.txt").write_text(text)
        cands.append({"id": cid, "name": name, "headline": role, "location": "", "profile_url": "", "linkedin": "",
                      "resume": "", "pages": 0,
                      "apps": [{"id": f"app-{i:03d}", "job": "Senior Backend Engineer", "job_id": "demo-job", "status": "Active",
                                "stage": "Application Review", "stage_id": "st-review", "stage_order": 1, "plan_id": plan,
                                "applied": f"2026-11-{1 + i % 28:02d}"}]})
        _write_json(p.dir / "extract" / f"{cid}.json", {
            "rubric": h, "current_role": role, "years_experience": yoe, "education": f"B.S. CS, {school}", "location": "",
            "signals": {s["key"]: {"value": s["key"] in on, "evidence": LINES[s["key"]].format(startup=startup) if s["key"] in on else ""} for s in RUBRIC},
            "highlights": f"{role}; " + (bullets[0] if bullets else ""), "concerns": "" if on else "Thin resume; little relevant experience."})
    _write_json(p.dir / "candidates.json", cands)
    return p.dir.name


def is_demo(project) -> bool:
    return bool(json.loads((project.dir / "project.json").read_text()).get("demo"))
