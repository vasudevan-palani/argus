"""Metrics configuration loader.

This module defines pydantic models for per-application metrics configuration
and helpers to load them from YAML files. The format is intentionally
extensible: each metric can specify a "source" (e.g. "cloudwatch", "prometheus").
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field


class MetricThreshold(BaseModel):
    warning: Optional[float] = None
    critical: Optional[float] = None


class ScoringThreshold(BaseModel):
    good: Optional[float] = None
    bad: Optional[float] = None


class ScoringSpec(BaseModel):
    weight: float = 0.0
    type: str = "numeric"
    aggregation: Optional[str] = None
    higher_is_better: bool = True
    thresholds: Optional[ScoringThreshold] = None
    mapping: Optional[dict] = None
    guardrail: Optional[dict] = None


class MetricSpec(BaseModel):
    id: str
    enabled: bool = True
    # Which backend/source this metric comes from. Allows future extensibility.
    source: str = "cloudwatch"

    # CloudWatch-specific fields (optional for other sources)
    namespace: Optional[str] = None
    metric_name: Optional[str] = None
    dimensions: dict = Field(default_factory=dict)
    stat: str = "Average"
    period_seconds: int = 300
    unit: Optional[str] = None
    threshold: Optional[MetricThreshold] = None
    # Optional scoring metadata used by the health evaluator to compute
    # weighted health scores per-application.
    scoring: Optional[ScoringSpec] = None


class MetricsConfig(BaseModel):
    application: dict
    metrics: list[MetricSpec] = Field(default_factory=list)


def load_metrics_config(path: str | Path) -> MetricsConfig:
    """Load metrics configuration from a YAML file and validate.

    Args:
        path: Path to YAML file.

    Returns:
        MetricsConfig instance.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Metrics config not found: {p}")

    with open(p) as f:
        raw = yaml.safe_load(f)

    return MetricsConfig.model_validate(raw)
