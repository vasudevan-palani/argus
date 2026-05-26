"""Simple CloudWatch metrics provider used by Argus.

This provider exposes a minimal API: given a MetricSpec from
metrics_loader.MetricSpec, it fetches the latest datapoint(s) using boto3.

In production you'd add retries, credential resolution, regional clients,
and async support; this is a focused starting point.
"""

from __future__ import annotations

from typing import Optional
from datetime import datetime, timedelta

import boto3


def _build_client(region: Optional[str] = None):
    if region:
        return boto3.client("cloudwatch", region_name=region)
    return boto3.client("cloudwatch")


def fetch_metric(metric_spec, region: Optional[str] = None):
    """Fetch the most recent datapoint for a CloudWatch metric.

    Args:
        metric_spec: object with attributes similar to MetricSpec (namespace, metric_name, dimensions, stat, period_seconds)
        region: optional AWS region to query.

    Returns:
        dict with 'Label' and 'Datapoints' from CloudWatch result, or None if no data.
    """
    client = _build_client(region)

    end_time = datetime.utcnow()
    start_time = end_time - timedelta(seconds=(metric_spec.period_seconds * 3))

    params = dict(
        Namespace=metric_spec.namespace,
        MetricName=metric_spec.metric_name,
        Dimensions=[{"Name": k, "Value": v} for k, v in (metric_spec.dimensions or {}).items()],
        StartTime=start_time,
        EndTime=end_time,
        Period=metric_spec.period_seconds,
        Statistics=[metric_spec.stat],
    )

    resp = client.get_metric_statistics(**params)
    # Return structure: Label + Datapoints
    return {"Label": resp.get("Label"), "Datapoints": resp.get("Datapoints", [])}
