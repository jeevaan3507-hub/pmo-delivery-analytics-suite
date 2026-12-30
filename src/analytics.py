"""PMO analytics, EVM reporting, and pure-Python Logistic Regression slippage model."""

from __future__ import annotations

import math
import pathlib
import random
import sqlite3
from dataclasses import dataclass
from typing import Any

from src.seed_pmo import DEFAULT_DB_PATH, seed_pmo_db

FEATURE_NAMES = ("story_points", "dependency_count", "blocker_days", "reopened_count")


@dataclass(frozen=True)
class SlippageModelResult:
    weights: dict[str, float]
    bias: float
    train_accuracy_pct: float
    test_accuracy_pct: float
    high_risk_count: int


def _ensure_db(db_path: pathlib.Path) -> None:
    if not db_path.exists():
        seed_pmo_db(db_path)


def _fetch_all(db_path: pathlib.Path, sql: str) -> list[dict[str, Any]]:
    _ensure_db(db_path)
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(sql).fetchall()]
    finally:
        conn.close()


def get_project_evm(db_path: pathlib.Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    return _fetch_all(db_path, "SELECT * FROM vw_project_evm ORDER BY cpi ASC")


def get_sprint_velocity(db_path: pathlib.Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    return _fetch_all(db_path, "SELECT * FROM vw_sprint_velocity")


def get_risk_summary(db_path: pathlib.Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    return _fetch_all(db_path, "SELECT * FROM vw_portfolio_risk_summary ORDER BY critical_risks DESC")


def _sigmoid(z: float) -> float:
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def train_slippage_model(
    db_path: pathlib.Path = DEFAULT_DB_PATH,
    lr: float = 0.08,
    epochs: int = 350,
) -> SlippageModelResult:
    """Train a standardized L2-regularized logistic regression model in pure Python."""
    rows = _fetch_all(
        db_path,
        "SELECT story_points, dependency_count, blocker_days, reopened_count, slipped FROM tasks ORDER BY task_id",
    )
    rng = random.Random(42)
    rng.shuffle(rows)
    n = len(rows)
    split = int(n * 0.8)
    raw_x = [[float(r[f]) for f in FEATURE_NAMES] for r in rows]
    raw_y = [int(r["slipped"]) for r in rows]

    # Fit scaler on training split only
    means = [sum(raw_x[i][j] for i in range(split)) / split for j in range(len(FEATURE_NAMES))]
    stds = [
        math.sqrt(sum((raw_x[i][j] - means[j]) ** 2 for i in range(split)) / split) or 1.0
        for j in range(len(FEATURE_NAMES))
    ]
    scaled_x = [[(x[j] - means[j]) / stds[j] for j in range(len(FEATURE_NAMES))] for x in raw_x]

    w = [0.0] * len(FEATURE_NAMES)
    b = 0.0
    l2 = 0.01

    for _ in range(epochs):
        grad_w = [0.0] * len(FEATURE_NAMES)
        grad_b = 0.0
        for i in range(split):
            z = sum(w[j] * scaled_x[i][j] for j in range(len(FEATURE_NAMES))) + b
            err = _sigmoid(z) - raw_y[i]
            for j in range(len(FEATURE_NAMES)):
                grad_w[j] += err * scaled_x[i][j]
            grad_b += err
        for j in range(len(FEATURE_NAMES)):
            w[j] -= lr * (grad_w[j] / split + l2 * w[j])
        b -= lr * (grad_b / split)

    def _acc(start: int, end: int) -> float:
        hits = 0
        for i in range(start, end):
            pred = 1 if _sigmoid(sum(w[j] * scaled_x[i][j] for j in range(len(FEATURE_NAMES))) + b) >= 0.5 else 0
            hits += int(pred == raw_y[i])
        return round(100.0 * hits / max(1, end - start), 2)

    high_risk = sum(
        1
        for x in scaled_x
        if _sigmoid(sum(w[j] * x[j] for j in range(len(FEATURE_NAMES))) + b) >= 0.70
    )

    return SlippageModelResult(
        weights={name: round(val, 4) for name, val in zip(FEATURE_NAMES, w)},
        bias=round(b, 4),
        train_accuracy_pct=_acc(0, split),
        test_accuracy_pct=_acc(split, n),
        high_risk_count=high_risk,
    )


def build_portfolio_status_memo(db_path: pathlib.Path = DEFAULT_DB_PATH) -> str:
    """Generate an executive RAG status memo grounded directly in SQL EVM views."""
    evm = get_project_evm(db_path)
    red = [p for p in evm if p["rag_status"] == "Red"]
    amber = [p for p in evm if p["rag_status"] == "Amber"]
    green = [p for p in evm if p["rag_status"] == "Green"]
    total_bac = sum(p["bac"] for p in evm)
    total_eac = sum(p["eac"] for p in evm)
    total_vac = total_bac - total_eac

    lines = [
        f"**Portfolio Headline:** {len(green)} Green · {len(amber)} Amber · {len(red)} Red across **{len(evm)} active initiatives**.",
        f"- **Budget At Completion (BAC):** ${total_bac:,.2f}",
        f"- **Forecast Estimate At Completion (EAC):** ${total_eac:,.2f} (projected variance: **${total_vac:,.2f}**)",
    ]
    if red:
        lines.append("\n**Escalations (Red Status):**")
        for p in red:
            lines.append(
                f"- **{p['project_name']}** ({p['project_manager']}): CPI `{p['cpi']}`, SPI `{p['spi']}`, "
                f"Slippage `{p['slippage_rate_pct']}%` → recommend scope triage & blocker clearance."
            )
    return "\n".join(lines)


if __name__ == "__main__":
    print(build_portfolio_status_memo())
    model = train_slippage_model()
    print(f"\nSlippage Model: Train={model.train_accuracy_pct}% | Test={model.test_accuracy_pct}% | Weights={model.weights}")
