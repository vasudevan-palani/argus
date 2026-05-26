"""Health check tool for Argus.

In a real system, this would query your actual monitoring infrastructure
(CloudWatch, Datadog, New Relic, etc.). For the POC, this returns
simulated health data that can be overridden via environment config.
"""

from __future__ import annotations

import os
from typing import Optional, Any
import logging

from pydantic import BaseModel, Field


class AlarmInfo(BaseModel):
    name: str
    state: str
    severity: str = "medium"


class DependencyHealth(BaseModel):
    service: str
    region: str
    status: str
    latency_ms: Optional[float] = None


class DeploymentInfo(BaseModel):
    status: str
    version: Optional[str] = None
    deployed_at: Optional[str] = None


class MetricThreshold(BaseModel):
    warning: Optional[float] = None
    critical: Optional[float] = None


class MetricDatum(BaseModel):
    id: str
    name: Optional[str] = None
    value: Optional[Any] = None
    unit: Optional[str] = None
    stat: Optional[str] = None
    threshold: Optional[MetricThreshold] = None
    scoring: Optional[dict] = None


class HealthData(BaseModel):
    """Generic health payload.

    Notes:
    - `metrics` is the canonical, extensible list of observed metrics.
    - The historical fields `availability_percent`, `error_rate_percent`, and
      `latency_p99_ms` remain for backward compatibility but are optional and
      can be populated from `metrics` by callers.
    """

    app_id: str
    region: str
    # legacy, kept optional for compatibility
    availability_percent: Optional[float] = None
    error_rate_percent: Optional[float] = None
    latency_p99_ms: Optional[float] = None
    # extensible metrics list
    metrics: list[MetricDatum] = Field(default_factory=list)
    alarms: list[AlarmInfo] = Field(default_factory=list)
    dependencies: list[DependencyHealth] = Field(default_factory=list)
    deployment: Optional[DeploymentInfo] = None
    synthetic_test_passed: Optional[bool] = None
    raw_source: str = "simulated"


# module logger
logger = logging.getLogger(__name__)


def _simulate_health(app_id: str, region: str) -> HealthData:
    """
    Simulate health data for demo purposes.
    In production, replace with real CloudWatch/Datadog/etc. API calls.

    Override via env vars:
      ARGUS_HEALTH_{APP_ID}_{REGION}_SCENARIO = healthy | degraded | down
    """
    scenario_key = f"ARGUS_HEALTH_{app_id.upper().replace('-', '_')}_{region.upper().replace('-', '_')}_SCENARIO"
    scenario = os.environ.get(scenario_key, "healthy").lower()
    logger.debug("Simulating health for %s in %s (scenario=%s)", app_id, region, scenario)

    if scenario == "down":
        return HealthData(
            app_id=app_id,
            region=region,
            availability_percent=0.0,
            error_rate_percent=100.0,
            latency_p99_ms=30000.0,
            metrics=[
                MetricDatum(id="availability_percent", name="availability", value=0.0, unit="Percent"),
                MetricDatum(id="error_rate_percent", name="error_rate", value=100.0, unit="Percent"),
                MetricDatum(id="latency_p99_ms", name="latency_p99", value=30000.0, unit="Milliseconds"),
            ],
            alarms=[
                AlarmInfo(name="TargetResponseTime", state="ALARM", severity="critical"),
                AlarmInfo(name="HealthyHostCount", state="ALARM", severity="critical"),
                AlarmInfo(name="HTTPCode_ELB_5XX_Count", state="ALARM", severity="critical"),
            ],
            dependencies=[
                DependencyHealth(service="RDS", region=region, status="unavailable"),
            ],
            synthetic_test_passed=False,
            deployment=DeploymentInfo(status="deployed", version="1.2.3"),
            raw_source="simulated",
        )
    elif scenario == "degraded":
        return HealthData(
            app_id=app_id,
            region=region,
            availability_percent=78.5,
            error_rate_percent=12.3,
            latency_p99_ms=8500.0,
            metrics=[
                MetricDatum(id="availability_percent", name="availability", value=78.5, unit="Percent"),
                MetricDatum(id="error_rate_percent", name="error_rate", value=12.3, unit="Percent"),
                MetricDatum(id="latency_p99_ms", name="latency_p99", value=8500.0, unit="Milliseconds"),
            ],
            alarms=[
                AlarmInfo(name="TargetResponseTime", state="ALARM", severity="high"),
                AlarmInfo(name="HTTPCode_ELB_5XX_Count", state="ALARM", severity="medium"),
            ],
            dependencies=[
                DependencyHealth(service="RDS", region=region, status="degraded", latency_ms=450.0),
            ],
            synthetic_test_passed=False,
            deployment=DeploymentInfo(status="deployed", version="1.2.3"),
            raw_source="simulated",
        )
    else:
        return HealthData(
            app_id=app_id,
            region=region,
            availability_percent=99.95,
            error_rate_percent=0.05,
            latency_p99_ms=250.0,
            metrics=[
                MetricDatum(id="availability_percent", name="availability", value=99.95, unit="Percent"),
                MetricDatum(id="error_rate_percent", name="error_rate", value=0.05, unit="Percent"),
                MetricDatum(id="latency_p99_ms", name="latency_p99", value=250.0, unit="Milliseconds"),
            ],
            alarms=[],
            dependencies=[
                DependencyHealth(service="RDS", region=region, status="healthy", latency_ms=12.0),
            ],
            synthetic_test_passed=True,
            deployment=DeploymentInfo(status="deployed", version="1.2.3"),
            raw_source="simulated",
        )


def get_health(app_id: str, region: str) -> HealthData:
    """
    Retrieve health data for an application in a specific region.

    Args:
        app_id: The application identifier (e.g., 'checkout-service')
        region: The AWS region (e.g., 'us-east-1')

    Returns:
        HealthData with availability, error rate, latency, alarms, etc.
    """
    # Try to load real metrics via the project's metrics loader. If the loader
    # is not implemented or fails, fall back to the simulated health data so
    # callers always receive a HealthData object.
    try:
        logger.debug("Attempting to load metrics for %s in %s", app_id, region)
        from .metrics_loader import load_metrics

        metrics_resp = load_metrics(app_id, region)
        logger.debug("Metrics loader returned: %s", metrics_resp if metrics_resp is not None else "<none>")
        if not metrics_resp:
            logger.info("Metrics loader returned no data for %s/%s — falling back to simulated partial health", app_id, region)
            data = _simulate_health(app_id, region)
            data.raw_source = "metrics_loader:partial"
            return data

        # If loader returns an explicit `metrics` list, convert it; if it
        # returns legacy keys, map them into both the legacy fields and
        # the new metrics list for compatibility.
        metrics_list = []
        if isinstance(metrics_resp, dict) and "metrics" in metrics_resp:
            for m in metrics_resp.get("metrics", []):
                # accept either dicts or already-constructed objects
                if isinstance(m, dict):
                    metrics_list.append(MetricDatum(**m))
                else:
                    metrics_list.append(MetricDatum(id=getattr(m, "id", "unknown"), value=getattr(m, "value", None)))
        else:
            # legacy mapping
            availability = metrics_resp.get("availability_percent")
            error_rate = metrics_resp.get("error_rate_percent")
            latency = metrics_resp.get("latency_p99_ms")
            if availability is not None:
                metrics_list.append(MetricDatum(id="availability_percent", name="availability", value=availability, unit="Percent"))
            if error_rate is not None:
                metrics_list.append(MetricDatum(id="error_rate_percent", name="error_rate", value=error_rate, unit="Percent"))
            if latency is not None:
                metrics_list.append(MetricDatum(id="latency_p99_ms", name="latency_p99", value=latency, unit="Milliseconds"))

        # If essential metrics are missing, still return partial results but
        # mark source accordingly.
        logger.debug("Constructing HealthData from %d metrics", len(metrics_list))

        hd = HealthData(
            app_id=app_id,
            region=region,
            metrics=metrics_list,
            alarms=[AlarmInfo(**a) for a in metrics_resp.get("alarms", [])] if isinstance(metrics_resp, dict) else [],
            dependencies=[DependencyHealth(**d) for d in metrics_resp.get("dependencies", [])] if isinstance(metrics_resp, dict) else [],
            synthetic_test_passed=metrics_resp.get("synthetic_test_passed") if isinstance(metrics_resp, dict) else None,
            deployment=DeploymentInfo(**metrics_resp.get("deployment")) if isinstance(metrics_resp, dict) and metrics_resp.get("deployment") else None,
            raw_source="metrics_loader",
        )

        # Populate legacy fields when available for backward compatibility
        for m in hd.metrics:
            if m.id == "availability_percent" and m.value is not None:
                hd.availability_percent = float(m.value)
            if m.id == "error_rate_percent" and m.value is not None:
                hd.error_rate_percent = float(m.value)
            if m.id == "latency_p99_ms" and m.value is not None:
                hd.latency_p99_ms = float(m.value)
        logger.info("Returning HealthData from metrics_loader for %s/%s (metrics=%d)", app_id, region, len(hd.metrics))
        return hd
    except Exception as exc:  # pragma: no cover - fallback path
        # On any loader error, log and return simulated health so callers still
        # receive a HealthData payload.
        logger.exception("Metrics loader failed for %s/%s — using simulated health", app_id, region)
        data = _simulate_health(app_id, region)
        data.raw_source = "simulated"
        # Add a non-model attribute with details to avoid changing schema; if
        # callers need this in JSON, they'd see `_raw_source_details`.
        try:
            setattr(data, "_raw_source_details", str(exc))
        except Exception:
            pass
        return data
