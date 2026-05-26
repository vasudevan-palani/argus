"""Metrics integration helpers for Argus.

Provides a simple registry for metric providers and a helper to fetch
metrics defined in a metrics YAML file.
"""

from __future__ import annotations

from typing import Dict, Callable, Any
from pathlib import Path

from ..config.metrics_loader import load_metrics_config, MetricSpec
from .cloudwatch_provider import fetch_metric as _cw_fetch_metric


# Provider registry (source name -> callalbe)
_providers: Dict[str, Callable[[MetricSpec, str | None], Any]] = {}


def register_provider(name: str, fn: Callable[[MetricSpec, str | None], Any]) -> None:
    _providers[name] = fn


def get_provider(name: str):
    return _providers.get(name)


def fetch_all_for_file(path: str | Path, region: str | None = None):
    """Load metrics config and fetch datapoints for all enabled metrics.

    Returns a dict mapping metric id -> provider result.
    """
    cfg = load_metrics_config(path)
    results = {}
    for m in cfg.metrics:
        if not m.enabled:
            continue
        prov = get_provider(m.source)
        if not prov:
            results[m.id] = {"error": f"no provider for source {m.source}"}
            continue
        results[m.id] = prov(m, region)

    return results


# Register built-in providers
register_provider("cloudwatch", _cw_fetch_metric)
