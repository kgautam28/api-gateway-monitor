"""SLA calculation and breach detection."""

import numpy as np
from datetime import datetime, timedelta
from typing import Optional


class SLACalculator:
    """Calculate SLA metrics from health check history."""

    def __init__(self):
        self.history: dict[str, list[dict]] = {}

    def record(self, result: dict):
        """Record a health check result."""
        name = result["endpoint_name"]
        if name not in self.history:
            self.history[name] = []
        self.history[name].append(result)

        # Trim to last 24 hours
        cutoff = (datetime.now() - timedelta(hours=24)).isoformat()
        self.history[name] = [
            r for r in self.history[name] if r["timestamp"] > cutoff
        ]

    def get_metrics(self, endpoint_name: str, sla_config: dict) -> dict:
        """Calculate SLA metrics for an endpoint."""
        checks = self.history.get(endpoint_name, [])
        if not checks:
            return {
                "endpoint": endpoint_name,
                "total_checks": 0,
                "uptime_pct": 100.0,
                "avg_latency_ms": 0,
                "p50_latency_ms": 0,
                "p95_latency_ms": 0,
                "p99_latency_ms": 0,
                "error_rate_pct": 0,
                "sla_breaches": [],
            }

        total = len(checks)
        healthy = sum(1 for c in checks if c["is_healthy"])
        latencies = [c["latency_ms"] for c in checks if c["is_healthy"]]
        errors = total - healthy

        uptime_pct = round(healthy / total * 100, 3) if total > 0 else 100
        error_rate_pct = round(errors / total * 100, 3) if total > 0 else 0
        avg_latency = round(np.mean(latencies), 2) if latencies else 0
        p50_latency = round(np.percentile(latencies, 50), 2) if latencies else 0
        p95_latency = round(np.percentile(latencies, 95), 2) if latencies else 0
        p99_latency = round(np.percentile(latencies, 99), 2) if latencies else 0

        # Check SLA breaches
        breaches = []
        if uptime_pct < sla_config.get("uptime_pct", 99):
            breaches.append({
                "metric": "uptime",
                "threshold": sla_config["uptime_pct"],
                "actual": uptime_pct,
                "severity": "critical" if uptime_pct < sla_config["uptime_pct"] - 1 else "warning",
            })
        if p99_latency > sla_config.get("latency_p99_ms", 1000):
            breaches.append({
                "metric": "latency_p99",
                "threshold": sla_config["latency_p99_ms"],
                "actual": p99_latency,
                "severity": "critical" if p99_latency > sla_config["latency_p99_ms"] * 2 else "warning",
            })
        if error_rate_pct > sla_config.get("error_rate_pct", 1):
            breaches.append({
                "metric": "error_rate",
                "threshold": sla_config["error_rate_pct"],
                "actual": error_rate_pct,
                "severity": "critical" if error_rate_pct > sla_config["error_rate_pct"] * 2 else "warning",
            })

        return {
            "endpoint": endpoint_name,
            "total_checks": total,
            "uptime_pct": uptime_pct,
            "avg_latency_ms": avg_latency,
            "p50_latency_ms": p50_latency,
            "p95_latency_ms": p95_latency,
            "p99_latency_ms": p99_latency,
            "error_rate_pct": error_rate_pct,
            "sla_breaches": breaches,
            "sla_status": "breached" if breaches else "healthy",
        }

    def get_all_metrics(self, endpoints_config: list[dict]) -> list[dict]:
        """Calculate SLA metrics for all endpoints."""
        return [
            self.get_metrics(ep["name"], ep.get("sla", {}))
            for ep in endpoints_config
        ]

    def get_latency_history(self, endpoint_name: str) -> list[dict]:
        """Get latency time series for an endpoint."""
        checks = self.history.get(endpoint_name, [])
        return [
            {"timestamp": c["timestamp"], "latency_ms": c["latency_ms"], "healthy": c["is_healthy"]}
            for c in checks
        ]
