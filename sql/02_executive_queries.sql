-- Executive PMO SQL Queries (Compatible with SQLite / DuckDB / PostgreSQL)

-- 1. Portfolio RAG Status Distribution
SELECT rag_status,
       COUNT(*) AS project_count,
       ROUND(SUM(bac), 2) AS total_bac,
       ROUND(SUM(eac), 2) AS total_eac,
       ROUND(SUM(vac), 2) AS total_vac
FROM vw_project_evm
GROUP BY rag_status
ORDER BY CASE rag_status WHEN 'Red' THEN 1 WHEN 'Amber' THEN 2 ELSE 3 END;

-- 2. Red-Status Projects Requiring Steering Committee Escalation
SELECT project_id, project_name, project_manager, cpi, spi, slippage_rate_pct, vac
FROM vw_project_evm
WHERE rag_status = 'Red'
ORDER BY cpi ASC;

-- 3. Sprint Carryover Hotspots (Highest Unfinished Work)
SELECT project_name,
       SUM(committed_points) AS committed,
       SUM(completed_points) AS completed,
       SUM(carryover_points) AS carryover,
       SUM(blocker_count) AS total_blockers,
       ROUND(100.0 * SUM(carryover_points) / NULLIF(SUM(committed_points), 0), 2) AS carryover_pct
FROM vw_sprint_velocity
GROUP BY project_name
ORDER BY carryover_pct DESC;

-- 4. Risk-Weighted Exposure Joined to EVM Health
SELECT e.project_name,
       e.rag_status,
       e.cpi,
       e.spi,
       r.open_risks,
       r.critical_risks,
       r.avg_severity_score
FROM vw_project_evm e
JOIN vw_portfolio_risk_summary r ON e.project_id = r.project_id
ORDER BY r.critical_risks DESC, e.cpi ASC;
