# Checkout Service

## Overview
The Checkout Service handles cart validation, payment processing, and order finalization.

## Architecture
- **Type**: Active-passive across us-east-1 (active) and us-west-2 (passive)
- **Entry**: ALB -> ECS Fargate tasks
- **Data**: RDS PostgreSQL (multi-AZ in active, read-replica in passive)
- **Queue**: SQS for async order fulfillment

## Key Metrics & Thresholds
- `invocations`: Expected >20 sum/min. Low counts indicate upstream routing issues or deployment problems.
- `availability`: Must stay >99.9%
- `error_rate`: >1% triggers investigation; >5% is critical
- `latency_p99`: >1s degrades UX; >3s blocks mobile clients

## Known Failure Modes
1. **Low invocation count** — Usually caused by:
   - CDN/WAF blocking traffic (check CloudFront/WAF rules)
   - Deployment in progress with bad task definition
   - ALB target group health check failing
2. **RDS connection pool exhaustion** — Check RDS `DatabaseConnections` metric
3. **SQS queue depth spike** — Downstream fulfillment service may be backlogged

## Runbook Quick Links
- Incident runbook: https://wiki.company.com/runbooks/checkout-service
- Rollback procedure: Re-deploy previous ECS task definition via CI pipeline

## Contacts
- Primary: Checkout Team Lead
- Secondary: Checkout Backup
