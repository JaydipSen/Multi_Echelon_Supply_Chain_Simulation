# Multi-Echelon Supply Chain Simulation & Resilience Lab

Streamlit application for exploring demand variability, inventory policies, supplier disruptions, lead times, capacity constraints, customer service, cost, and resilience in a simplified Supplier → Factory → Distribution Center → Customer network.

> All starting data are illustrative. This is an educational simulation—not a calibrated company digital twin.

## Features
- Demand with trend, seasonality, and random variation
- Supplier disruption state and capacity reduction
- Factory capacity constraints and inventory target
- Supplier-to-factory and factory-to-DC lead-time pipelines
- DC inventory targets and safety-stock setting
- Customer shipments, unmet demand, and backorders
- Transport/DC disruption losses
- Optional emergency expediting
- Purchase, production, transport, holding, backorder, and expedite costs
- Executive KPI dashboard
- Time-series visualizations of demand, shipment, inventory, backlog
- Material flow and pipeline charts
- Cost composition and period cost profile
- Disruption/backlog response chart
- Monte Carlo replications with distributions and percentile summaries
- Scenario comparison: baseline, severe disruption, resilience investment, lean inventory
- Inventory-cover sensitivity analysis
- CSV exports

## Install
Python 3.10+ is recommended.

```bash
python -m venv .venv
```

Activate it (Windows):
```bash
.venv\\Scripts\\activate
```

Activate it (macOS/Linux):
```bash
source .venv/bin/activate
```

Install dependencies:
```bash
pip install -r requirements.txt
```

## Run
```bash
streamlit run app.py
```
The app opens in your browser, normally at `http://localhost:8501`.

## Deploy on Streamlit Community Cloud
1. Upload `app.py`, `requirements.txt`, and `README.md` to a GitHub repository.
2. Create a new app in Streamlit Community Cloud and connect the repository.
3. Select `app.py` as the main file.
4. Deploy.

## Model outline
Demand is generated from a trend-adjusted mean, seasonal multiplier, and normal random variation. Inventory targets are based on mean demand coverage and safety stock. Replenishment orders enter pipelines according to configured lead times. Supplier disruptions reduce available capacity and can persist for multiple periods. Customer demand is served from DC inventory; unmet demand is carried as backlog. Cost components are accumulated.

## KPIs
- Fill rate = cumulative shipments / cumulative demand
- Total and category costs
- Average DC inventory and factory finished-goods inventory
- Average and maximum backlog
- Disrupted periods and expedited units
- Inventory-turn proxy

## Scenarios
- Baseline operating policy
- Severe disruption (higher disruption intensity and lower capacity)
- Resilience investment (lower disruption intensity, increased capacity and safety stock, expediting enabled)
- Lean inventory (lower safety stock)

Scenario and Monte Carlo results are stochastic and should be interpreted as distributions. Use consistent seeds for reproducible teaching runs.

## Teaching workflow
1. Start with baseline.
2. Increase demand variability and lead times.
3. Increase disruption frequency/duration and capacity loss.
4. Compare the lean and resilience scenarios.
5. Inspect Monte Carlo percentile outcomes.
6. Explore inventory-cover sensitivity.
7. Discuss cost, service, resilience, and model limitations.

## Limitations and future work
The model uses simplified pipeline and production logic. It does not represent multiple SKUs, BOMs, multiple suppliers, stochastic lead times, detailed order tracking, routing, correlated node failures, supplier allocation, or calibrated real-company data. A real digital twin should add explicit state and order tracking at each node, validated timing rules, and company-specific data.

## License
MIT License. Adapt for education and research.
