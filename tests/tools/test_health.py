import pytest


def test_get_health_loader_success(monkeypatch):
    from argus.tools import health

    def fake_load_metrics(app_id, region):
        return {
            "availability_percent": 99.9,
            "error_rate_percent": 0.1,
            "latency_p99_ms": 120.0,
            "alarms": [],
            "dependencies": [],
            "synthetic_test_passed": True,
            "deployment": {"status": "deployed", "version": "2.0.0"},
        }

    monkeypatch.setattr("argus.tools.metrics_loader.load_metrics", fake_load_metrics)

    hd = health.get_health("checkout-service", "us-east-1")
    assert hd.raw_source == "metrics_loader"
    assert hd.availability_percent == pytest.approx(99.9)
    assert hd.deployment and hd.deployment.version == "2.0.0"


def test_get_health_loader_partial(monkeypatch):
    from argus.tools import health

    def fake_load_metrics(app_id, region):
        return {"availability_percent": 99.9}  # missing other keys

    monkeypatch.setattr("argus.tools.metrics_loader.load_metrics", fake_load_metrics)

    hd = health.get_health("checkout-service", "us-east-1")
    assert hd.raw_source.startswith("metrics_loader:partial") or hd.raw_source == "metrics_loader:partial"


def test_get_health_loader_exception(monkeypatch):
    from argus.tools import health

    def fake_load_metrics(app_id, region):
        raise RuntimeError("no creds")

    monkeypatch.setattr("argus.tools.metrics_loader.load_metrics", fake_load_metrics)

    hd = health.get_health("checkout-service", "us-east-1")
    assert hd.raw_source == "simulated"
    # ensure fallback includes an attribute with details
    assert hasattr(hd, "_raw_source_details")
