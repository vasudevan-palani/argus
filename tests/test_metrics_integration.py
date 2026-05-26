import json
from unittest.mock import patch, MagicMock

from argus.metrics import fetch_all_for_file


def test_fetch_all_uses_cloudwatch_provider(tmp_path):
    sample = tmp_path / "sample.metrics.yaml"
    sample.write_text(
        """
application:
  name: test-app
  environment: prod
  region: us-east-1

metrics:
  - id: cpu
    enabled: true
    source: cloudwatch
    namespace: AWS/EC2
    metric_name: CPUUtilization
    dimensions:
      InstanceId: i-0
    stat: Average
    period_seconds: 60
"""
    )

    fake_resp = {"Label": "CPUUtilization", "Datapoints": [{"Timestamp": "now", "Average": 5.0}]}

    with patch("argus.metrics.cloudwatch_provider.boto3.client") as mock_client_ctor:
        mock_client = MagicMock()
        mock_client.get_metric_statistics.return_value = {"Label": "CPUUtilization", "Datapoints": []}
        mock_client_ctor.return_value = mock_client

        results = fetch_all_for_file(sample)

        assert "cpu" in results
        # provider returned structure with Label key
        assert isinstance(results["cpu"], dict)
