# Power BI Companion Kit (PMO EVM)

1. Run `python -m src.seed_pmo` to create `data/pmo_portfolio.db`.
2. Load `projects`, `budget_monthly`, `sprints`, `tasks`, and `risks` into Power BI Desktop.
3. Paste the formulas in `dax_measures.dax` to build an EVM Scatter Matrix (`SPI` vs `CPI`), Budget Variance (`VAC`) waterfall, and RAG status cards.
