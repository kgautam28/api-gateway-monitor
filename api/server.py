"""FastAPI server for monitoring API and dashboard."""

import asyncio
import yaml
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from monitor.checker import check_all_endpoints
from monitor.sla import SLACalculator

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

with open("config.yaml") as f:
    config = yaml.safe_load(f)

sla_calc = SLACalculator()
latest_results: list[dict] = []
monitor_task = None


async def run_monitor():
    """Background task to periodically check endpoints."""
    global latest_results
    interval = config["monitor"]["check_interval_seconds"]
    timeout = config["monitor"]["timeout_seconds"]

    while True:
        try:
            results = await check_all_endpoints(config["endpoints"], timeout)
            latest_results = [r.to_dict() for r in results]
            for result in latest_results:
                sla_calc.record(result)

            healthy = sum(1 for r in results if r.is_healthy)
            logger.info(f"Health check: {healthy}/{len(results)} endpoints healthy")
        except Exception as e:
            logger.error(f"Monitor error: {e}")

        await asyncio.sleep(interval)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global monitor_task
    monitor_task = asyncio.create_task(run_monitor())
    yield
    monitor_task.cancel()


app = FastAPI(title="API Gateway Monitor", lifespan=lifespan)


@app.get("/api/status")
def get_status():
    return {
        "endpoints": latest_results,
        "total": len(latest_results),
        "healthy": sum(1 for r in latest_results if r["is_healthy"]),
        "unhealthy": sum(1 for r in latest_results if not r["is_healthy"]),
    }


@app.get("/api/sla")
def get_sla():
    return sla_calc.get_all_metrics(config["endpoints"])


@app.get("/api/sla/{endpoint_name}")
def get_endpoint_sla(endpoint_name: str):
    ep_config = next((e for e in config["endpoints"] if e["name"] == endpoint_name), None)
    if not ep_config:
        return {"error": "Endpoint not found"}
    return {
        "metrics": sla_calc.get_metrics(endpoint_name, ep_config.get("sla", {})),
        "history": sla_calc.get_latency_history(endpoint_name),
    }


@app.get("/api/breaches")
def get_breaches():
    all_metrics = sla_calc.get_all_metrics(config["endpoints"])
    breaches = []
    for m in all_metrics:
        for b in m.get("sla_breaches", []):
            breaches.append({"endpoint": m["endpoint"], **b})
    return {"breaches": breaches, "total": len(breaches)}


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>API Gateway Monitor</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0a0a0a; color: #e0e0e0; }
        .header { background: linear-gradient(135deg, #1a1a2e, #16213e); padding: 1rem 2rem; display: flex; justify-content: space-between; align-items: center; }
        .header h1 { font-size: 1.2rem; }
        .header .refresh { color: #8b949e; font-size: 0.8rem; }
        .container { max-width: 1300px; margin: 0 auto; padding: 1.5rem; }
        .kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1.5rem; }
        .kpi { background: #1a1a2e; border-radius: 8px; padding: 1.25rem; text-align: center; border: 1px solid #30363d; }
        .kpi-value { font-size: 2rem; font-weight: 700; }
        .kpi-value.green { color: #3fb950; }
        .kpi-value.red { color: #f85149; }
        .kpi-value.yellow { color: #d29922; }
        .kpi-label { font-size: 0.75rem; color: #8b949e; text-transform: uppercase; letter-spacing: 1px; margin-top: 0.25rem; }
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(380px, 1fr)); gap: 1rem; margin-bottom: 1.5rem; }
        .ep-card { background: #1a1a2e; border-radius: 8px; padding: 1.25rem; border: 1px solid #30363d; }
        .ep-card.breached { border-color: #f85149; }
        .ep-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.75rem; }
        .ep-name { font-weight: 600; font-size: 1rem; }
        .dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
        .dot.green { background: #3fb950; }
        .dot.red { background: #f85149; }
        .dot.yellow { background: #d29922; }
        .metrics-row { display: flex; justify-content: space-between; margin-bottom: 0.4rem; font-size: 0.85rem; }
        .metrics-row .label { color: #8b949e; }
        .breach-tag { display: inline-block; background: #2d0000; color: #f85149; padding: 0.15rem 0.5rem; border-radius: 4px; font-size: 0.7rem; font-weight: 600; margin-top: 0.5rem; }
        .section { background: #1a1a2e; border: 1px solid #30363d; border-radius: 8px; margin-bottom: 1.5rem; }
        .section-header { padding: 1rem; border-bottom: 1px solid #30363d; font-weight: 600; }
        table { width: 100%; border-collapse: collapse; }
        th { padding: 0.5rem 1rem; text-align: left; font-size: 0.7rem; color: #8b949e; text-transform: uppercase; border-bottom: 1px solid #30363d; }
        td { padding: 0.5rem 1rem; font-size: 0.85rem; border-bottom: 1px solid #21262d; }
    </style>
</head>
<body>
    <div class="header">
        <h1>API Gateway Monitor</h1>
        <span class="refresh" id="lastUpdate">Loading...</span>
    </div>
    <div class="container">
        <div class="kpi-grid" id="kpis"></div>
        <div class="grid" id="endpoints"></div>
        <div class="section" id="breaches-section" style="display:none">
            <div class="section-header">SLA Breaches</div>
            <table>
                <thead><tr><th>Endpoint</th><th>Metric</th><th>Threshold</th><th>Actual</th><th>Severity</th></tr></thead>
                <tbody id="breaches"></tbody>
            </table>
        </div>
    </div>
    <script>
        async function refresh() {
            const [status, sla, breaches] = await Promise.all([
                fetch('/api/status').then(r => r.json()),
                fetch('/api/sla').then(r => r.json()),
                fetch('/api/breaches').then(r => r.json()),
            ]);

            document.getElementById('lastUpdate').textContent = 'Last updated: ' + new Date().toLocaleTimeString();

            // KPIs
            document.getElementById('kpis').innerHTML = [
                { value: status.total, label: 'Endpoints', cls: '' },
                { value: status.healthy, label: 'Healthy', cls: 'green' },
                { value: status.unhealthy, label: 'Unhealthy', cls: status.unhealthy > 0 ? 'red' : 'green' },
                { value: breaches.total, label: 'SLA Breaches', cls: breaches.total > 0 ? 'red' : 'green' },
            ].map(k => '<div class="kpi"><div class="kpi-value ' + k.cls + '">' + k.value + '</div><div class="kpi-label">' + k.label + '</div></div>').join('');

            // Endpoint cards
            const slaMap = {};
            sla.forEach(s => slaMap[s.endpoint] = s);

            document.getElementById('endpoints').innerHTML = status.endpoints.map(ep => {
                const m = slaMap[ep.endpoint_name] || {};
                const hasBreach = (m.sla_breaches || []).length > 0;
                const dotClass = !ep.is_healthy ? 'red' : hasBreach ? 'yellow' : 'green';
                return '<div class="ep-card' + (hasBreach ? ' breached' : '') + '">' +
                    '<div class="ep-header"><span class="ep-name">' + ep.endpoint_name + '</span><span class="dot ' + dotClass + '"></span></div>' +
                    '<div class="metrics-row"><span class="label">Status</span><span>' + (ep.status_code || 'N/A') + '</span></div>' +
                    '<div class="metrics-row"><span class="label">Latency</span><span>' + ep.latency_ms + 'ms</span></div>' +
                    '<div class="metrics-row"><span class="label">Uptime</span><span>' + (m.uptime_pct || '-') + '%</span></div>' +
                    '<div class="metrics-row"><span class="label">P99 Latency</span><span>' + (m.p99_latency_ms || '-') + 'ms</span></div>' +
                    '<div class="metrics-row"><span class="label">Error Rate</span><span>' + (m.error_rate_pct || '0') + '%</span></div>' +
                    '<div class="metrics-row"><span class="label">Checks</span><span>' + (m.total_checks || 0) + '</span></div>' +
                    (hasBreach ? '<div class="breach-tag">SLA BREACH</div>' : '') +
                    '</div>';
            }).join('');

            // Breaches table
            if (breaches.total > 0) {
                document.getElementById('breaches-section').style.display = 'block';
                document.getElementById('breaches').innerHTML = breaches.breaches.map(b =>
                    '<tr><td>' + b.endpoint + '</td><td>' + b.metric + '</td><td>' + b.threshold + '</td>' +
                    '<td>' + b.actual + '</td><td style="color:' + (b.severity === 'critical' ? '#f85149' : '#d29922') + '">' + b.severity + '</td></tr>'
                ).join('');
            }
        }

        refresh();
        setInterval(refresh, 30000);
    </script>
</body>
</html>"""
