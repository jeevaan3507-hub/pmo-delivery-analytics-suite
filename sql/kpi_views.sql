-- Analytical SQL views for PMO Delivery, EVM, and Sprint Health (SQLite)

DROP VIEW IF EXISTS vw_project_evm;
DROP VIEW IF EXISTS vw_sprint_velocity;
DROP VIEW IF EXISTS vw_portfolio_risk_summary;

CREATE VIEW vw_project_evm AS
WITH budget_agg AS (
    SELECT project_id,
           SUM(planned_value) AS pv,
           SUM(earned_value) AS ev,
           SUM(actual_cost) AS ac
    FROM budget_monthly
    GROUP BY project_id
),
task_agg AS (
    SELECT project_id,
           COUNT(*) AS total_tasks,
           SUM(CASE WHEN status = 'Done' THEN 1 ELSE 0 END) AS done_tasks,
           SUM(CASE WHEN slipped = 1 THEN 1 ELSE 0 END) AS slipped_tasks,
           ROUND(AVG(cycle_time_days), 2) AS avg_cycle_time_days
    FROM tasks
    GROUP BY project_id
)
SELECT p.project_id,
       p.project_name,
       p.program,
       p.project_manager,
       p.bac,
       ROUND(b.pv, 2) AS planned_value,
       ROUND(b.ev, 2) AS earned_value,
       ROUND(b.ac, 2) AS actual_cost,
       ROUND(b.ev - b.ac, 2) AS cost_variance,
       ROUND(b.ev - b.pv, 2) AS schedule_variance,
       ROUND(b.ev / NULLIF(b.ac, 0), 3) AS cpi,
       ROUND(b.ev / NULLIF(b.pv, 0), 3) AS spi,
       ROUND(p.bac / NULLIF(b.ev / NULLIF(b.ac, 0), 0), 2) AS eac,
       ROUND(p.bac - (p.bac / NULLIF(b.ev / NULLIF(b.ac, 0), 0)), 2) AS vac,
       t.total_tasks,
       t.done_tasks,
       ROUND(100.0 * t.slipped_tasks / NULLIF(t.total_tasks, 0), 2) AS slippage_rate_pct,
       t.avg_cycle_time_days,
       CASE
           WHEN (b.ev / NULLIF(b.ac, 0)) < 0.90 OR (b.ev / NULLIF(b.pv, 0)) < 0.88 THEN 'Red'
           WHEN (b.ev / NULLIF(b.ac, 0)) < 0.97 OR (b.ev / NULLIF(b.pv, 0)) < 0.95 THEN 'Amber'
           ELSE 'Green'
       END AS rag_status
FROM projects p
JOIN budget_agg b ON p.project_id = b.project_id
JOIN task_agg t ON p.project_id = t.project_id;

CREATE VIEW vw_sprint_velocity AS
SELECT s.project_id,
       p.project_name,
       s.sprint_num,
       s.committed_points,
       s.completed_points,
       ROUND(100.0 * s.completed_points / NULLIF(s.committed_points, 0), 2) AS completion_pct,
       ROUND(AVG(s.completed_points) OVER (
           PARTITION BY s.project_id
           ORDER BY s.sprint_num
           ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
       ), 2) AS rolling_3_sprint_velocity,
       s.carryover_points,
       s.blocker_count
FROM sprints s
JOIN projects p ON s.project_id = p.project_id
ORDER BY s.project_id, s.sprint_num;

CREATE VIEW vw_portfolio_risk_summary AS
SELECT p.project_id,
       p.project_name,
       COUNT(r.risk_id) AS open_risks,
       SUM(CASE WHEN r.severity_score >= 15 THEN 1 ELSE 0 END) AS critical_risks,
       ROUND(AVG(r.severity_score), 2) AS avg_severity_score
FROM projects p
LEFT JOIN risks r ON p.project_id = r.project_id AND r.status = 'Open'
GROUP BY p.project_id, p.project_name;
