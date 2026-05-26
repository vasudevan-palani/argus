"""Metrics loader that reads per-application metric configs and fetches
data from providers (CloudWatch) configured in the metric specs.

This implementation is intentionally small and synchronous for the POC. It
loads YAML configs via `argus.config.metrics_loader` and uses
`argus.metrics.cloudwatch_provider` to fetch datapoints.
"""

from __future__ import annotations

from typing import Any
from pathlib import Path
import os
from datetime import datetime
import logging

from ..config import metrics_loader as config_loader
from ..metrics import cloudwatch_provider


# module logger
logger = logging.getLogger(__name__)


def load_metrics(app_id: str, region: str) -> dict[str, Any]:
    """Load normalized metrics for an application.

    Returns a dict with a `metrics` list of dicts: {id, name, value, unit, stat, threshold}
    If the metrics config or data is missing, returns an empty dict.
    """
    logger.debug("load_metrics called for app=%s region=%s", app_id, region)

    # Determine metrics directory: prefer ARGUS_METRICS_DIR, else search
    # upwards from the repo for a 'monitoring' directory.
    metrics_dir = None
    env_dir = os.environ.get("ARGUS_METRICS_DIR")
    if env_dir:
        metrics_dir = Path(env_dir)
        logger.debug("Using ARGUS_METRICS_DIR=%s", metrics_dir)
    else:
        p = Path(__file__).resolve()
        for parent in p.parents:
            candidate = parent / "monitoring"
            if candidate.exists() and candidate.is_dir():
                metrics_dir = candidate
                logger.debug("Found monitoring directory at %s", metrics_dir)
                break

    if not metrics_dir:
        logger.info("No monitoring directory found for app=%s; returning empty metrics", app_id)
        return {}

    metrics_file = metrics_dir / f"{app_id}.metrics.yaml"
    if not metrics_file.exists():
        logger.info("Metrics file not found: %s", metrics_file)
        return {}

    logger.debug("Loading metrics config from %s", metrics_file)

    cfg = config_loader.load_metrics_config(metrics_file)

    results: list[dict[str, Any]] = []

    logger.debug("Parsed %d metric specs for %s", len(cfg.metrics), app_id)

    for spec in cfg.metrics:
        if not spec.enabled:
            logger.debug("Skipping disabled metric spec: %s", spec.id)
            continue

        logger.debug("Processing metric spec: id=%s name=%s source=%s", spec.id, spec.metric_name, spec.source)

        if spec.source == "cloudwatch":
            try:
                resp = cloudwatch_provider.fetch_metric(spec, region)
            except Exception:
                logger.exception("CloudWatch fetch failed for spec=%s", spec.id)
                continue

            if not resp or not resp.get("Datapoints"):
                logger.debug("No datapoints for spec=%s", spec.id)
                continue

            dps = resp["Datapoints"]
            latest = max(dps, key=lambda d: d.get("Timestamp", datetime.min))

            value = None
            stat_key = spec.stat
            for key in (stat_key, stat_key.capitalize(), stat_key.upper()):
                if key in latest:
                    value = latest.get(key)
                    break

            datum = {
                "id": spec.id,
                "name": spec.metric_name or spec.id,
                "value": value,
                "unit": spec.unit,
                "stat": spec.stat,
            }
            if spec.threshold:
                datum["threshold"] = spec.threshold.model_dump()
            # include scoring metadata when provided so evaluator can use it
            if getattr(spec, "scoring", None) is not None:
                try:
                    datum["scoring"] = spec.scoring.model_dump()
                except Exception:
                    datum["scoring"] = None

            logger.debug("Fetched metric %s -> value=%s unit=%s", spec.id, value, spec.unit)
            results.append(datum)
        else:
            logger.debug("Ignoring unsupported metric source '%s' for spec=%s", spec.source, spec.id)
            continue

    logger.info("Returning %d metrics for app=%s", len(results), app_id)
    logger.info("Metrics data: %s", results)
    return {"metrics": results}
