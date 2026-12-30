"""Unit tests for PMO Delivery Analytics Suite."""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from src.analytics import (
    build_portfolio_status_memo,
    get_project_evm,
    get_risk_summary,
    get_sprint_velocity,
    train_slippage_model,
)
from src.seed_pmo import seed_pmo_db


class TestPMOAnalytics(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db_path = pathlib.Path(cls._tmp.name) / "test_pmo.db"
        cls.counts = seed_pmo_db(cls.db_path, seed=101)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_seed_counts(self) -> None:
        self.assertEqual(self.counts["projects"], 8)
        self.assertEqual(self.counts["sprints"], 48)
        self.assertEqual(self.counts["tasks"], 672)

    def test_evm_views_and_rag_classification(self) -> None:
        evm = get_project_evm(self.db_path)
        self.assertEqual(len(evm), 8)
        statuses = {p["rag_status"] for p in evm}
        self.assertIn("Red", statuses)
        self.assertIn("Green", statuses)
        for p in evm:
            self.assertAlmostEqual(p["cost_variance"], round(p["earned_value"] - p["actual_cost"], 2), places=1)

    def test_velocity_and_risks(self) -> None:
        vel = get_sprint_velocity(self.db_path)
        self.assertEqual(len(vel), 48)
        risks = get_risk_summary(self.db_path)
        self.assertEqual(len(risks), 8)

    def test_slippage_model_learns_signal(self) -> None:
        res = train_slippage_model(self.db_path)
        self.assertGreater(res.test_accuracy_pct, 70.0)
        self.assertGreater(res.weights["blocker_days"], 0.0)

    def test_status_memo(self) -> None:
        memo = build_portfolio_status_memo(self.db_path)
        self.assertIn("Portfolio Headline:", memo)
        self.assertIn("Escalations (Red Status):", memo)


if __name__ == "__main__":
    unittest.main()
