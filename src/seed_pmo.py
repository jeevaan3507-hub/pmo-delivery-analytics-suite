"""Deterministic synthetic PMO portfolio database generator (SQLite).

Note: All projects, budgets, sprints, tasks, and risks are synthetic/simulated
data created exclusively for Business Analyst & Project Manager portfolio use.
"""

from __future__ import annotations

import pathlib
import random
import sqlite3

DEFAULT_DB_PATH = pathlib.Path(__file__).resolve().parent.parent / "data" / "pmo_portfolio.db"
SQL_VIEWS_PATH = pathlib.Path(__file__).resolve().parent.parent / "sql" / "kpi_views.sql"

PROJECTS = [
    ("PRJ-01", "ERP Finance Modernization", "Core Ops", "Ananya Rao", 480000.0, 0.86, 0.84),
    ("PRJ-02", "Customer Onboarding Portal", "Growth", "Carlos Mendez", 320000.0, 1.03, 0.99),
    ("PRJ-03", "GenAI Support Copilot", "AI Platform", "Priya Nair", 290000.0, 0.95, 0.93),
    ("PRJ-04", "Cloud Data Warehouse v2", "Data", "Jordan Lee", 410000.0, 1.06, 1.02),
    ("PRJ-05", "Mobile Checkout Redesign", "Growth", "Elena Novak", 210000.0, 0.92, 0.96),
    ("PRJ-06", "Zero-Trust Identity Rollout", "Security", "Marcus Rivera", 350000.0, 0.88, 0.87),
    ("PRJ-07", "Pricing Engine Automation", "Revenue Ops", "David Patel", 190000.0, 1.02, 1.04),
    ("PRJ-08", "Self-Serve BI Enablement", "Data", "Sarah Chen", 160000.0, 1.01, 0.97),
]

SCHEMA_DDL = """
DROP TABLE IF EXISTS risks;
DROP TABLE IF EXISTS tasks;
DROP TABLE IF EXISTS sprints;
DROP TABLE IF EXISTS budget_monthly;
DROP TABLE IF EXISTS projects;

CREATE TABLE projects (
    project_id TEXT PRIMARY KEY,
    project_name TEXT NOT NULL,
    program TEXT NOT NULL,
    project_manager TEXT NOT NULL,
    bac REAL NOT NULL
);

CREATE TABLE budget_monthly (
    id INTEGER PRIMARY KEY,
    project_id TEXT NOT NULL,
    month_index INTEGER NOT NULL,
    year_month TEXT NOT NULL,
    planned_value REAL NOT NULL,
    earned_value REAL NOT NULL,
    actual_cost REAL NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id)
);

CREATE TABLE sprints (
    sprint_id INTEGER PRIMARY KEY,
    project_id TEXT NOT NULL,
    sprint_num INTEGER NOT NULL,
    committed_points INTEGER NOT NULL,
    completed_points INTEGER NOT NULL,
    carryover_points INTEGER NOT NULL,
    blocker_count INTEGER NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id)
);

CREATE TABLE tasks (
    task_id INTEGER PRIMARY KEY,
    project_id TEXT NOT NULL,
    sprint_num INTEGER NOT NULL,
    story_points INTEGER NOT NULL,
    dependency_count INTEGER NOT NULL,
    blocker_days REAL NOT NULL,
    reopened_count INTEGER NOT NULL,
    cycle_time_days REAL NOT NULL,
    status TEXT NOT NULL,
    slipped INTEGER NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id)
);

CREATE TABLE risks (
    risk_id INTEGER PRIMARY KEY,
    project_id TEXT NOT NULL,
    category TEXT NOT NULL,
    probability INTEGER NOT NULL,
    impact INTEGER NOT NULL,
    severity_score INTEGER NOT NULL,
    status TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects (project_id)
);
"""


def seed_pmo_db(db_path: pathlib.Path = DEFAULT_DB_PATH, seed: int = 101) -> dict[str, int]:
    rng = random.Random(seed)
    db_path = pathlib.Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    try:
        conn.executescript(SCHEMA_DDL)

        proj_rows = [(p[0], p[1], p[2], p[3], p[4]) for p in PROJECTS]
        conn.executemany("INSERT INTO projects VALUES (?, ?, ?, ?, ?)", proj_rows)

        budget_rows = []
        sprint_rows = []
        task_rows = []
        risk_rows = []
        bid = sid = tid = rid = 1

        for pid, _, _, _, bac, target_cpi, target_spi in PROJECTS:
            # 6 months of EVM actuals
            monthly_pv_base = (bac * 0.72) / 6.0
            for m in range(1, 7):
                ym = f"2026-{m + 6:02d}"
                pv = round(monthly_pv_base * rng.uniform(0.92, 1.08), 2)
                spi_m = target_spi * rng.uniform(0.95, 1.05)
                cpi_m = target_cpi * rng.uniform(0.95, 1.05)
                ev = round(pv * spi_m, 2)
                ac = round(ev / max(cpi_m, 0.5), 2)
                budget_rows.append((bid, pid, m, ym, pv, ev, ac))
                bid += 1

            # 6 sprints per project
            for snum in range(1, 7):
                committed = rng.randint(32, 54)
                completion_ratio = min(1.05, max(0.65, target_spi * rng.uniform(0.90, 1.06)))
                completed = min(committed, int(round(committed * completion_ratio)))
                carryover = max(0, committed - completed)
                blockers = rng.randint(1, 5) if target_spi < 0.92 else rng.randint(0, 2)
                sprint_rows.append((sid, pid, snum, committed, completed, carryover, blockers))
                sid += 1

                # 14 tasks per sprint (672 total)
                for _ in range(14):
                    pts = rng.choice([1, 2, 3, 5, 8, 13])
                    deps = rng.randint(0, 4)
                    b_days = round(rng.uniform(0.0, 6.0) if target_spi < 0.92 else rng.uniform(0.0, 2.5), 1)
                    reopened = rng.choices([0, 1, 2], weights=[0.72, 0.21, 0.07])[0]
                    risk_logit = -2.2 + 0.22 * pts + 0.55 * deps + 0.45 * b_days + 0.65 * reopened
                    if target_spi < 0.92:
                        risk_logit += 0.6
                    prob_slip = 1.0 / (1.0 + (2.718281828 ** (-risk_logit)))
                    slipped = 1 if rng.random() < prob_slip else 0
                    cycle = round(max(1.0, pts * 1.1 + b_days + reopened * 1.5 + (3.5 if slipped else 0.0) + rng.uniform(-0.8, 1.2)), 1)
                    status = "Done" if snum < 6 or rng.random() < 0.72 else rng.choice(["In Progress", "Blocked"])
                    task_rows.append((tid, pid, snum, pts, deps, b_days, reopened, cycle, status, slipped))
                    tid += 1

            # 5 risks per project
            cats = ["Vendor", "Scope", "Security", "Resource", "Integration"]
            for cat in cats:
                prob = rng.randint(2, 5) if target_spi < 0.92 else rng.randint(1, 3)
                impact = rng.randint(3, 5) if target_cpi < 0.92 else rng.randint(2, 4)
                status = "Open" if rng.random() < 0.75 else "Mitigated"
                risk_rows.append((rid, pid, cat, prob, impact, prob * impact, status))
                rid += 1

        conn.executemany("INSERT INTO budget_monthly VALUES (?, ?, ?, ?, ?, ?, ?)", budget_rows)
        conn.executemany("INSERT INTO sprints VALUES (?, ?, ?, ?, ?, ?, ?)", sprint_rows)
        conn.executemany("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", task_rows)
        conn.executemany("INSERT INTO risks VALUES (?, ?, ?, ?, ?, ?, ?)", risk_rows)

        if SQL_VIEWS_PATH.exists():
            conn.executescript(SQL_VIEWS_PATH.read_text(encoding="utf-8"))

        conn.commit()
        return {
            "projects": len(proj_rows),
            "budget_monthly": len(budget_rows),
            "sprints": len(sprint_rows),
            "tasks": len(task_rows),
            "risks": len(risk_rows),
        }
    finally:
        conn.close()


if __name__ == "__main__":
    counts = seed_pmo_db()
    print(f"Seeded PMO warehouse at {DEFAULT_DB_PATH}: {counts}")
