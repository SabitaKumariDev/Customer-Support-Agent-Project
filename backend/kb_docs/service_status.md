# AcmeCloud Service Status Information

## Status Page

Our real-time service status is available at: status.acmecloud.io

## Status Definitions

### Operational
All systems functioning normally with no known issues.

### Degraded Performance
Service is available but experiencing slower than normal response times.

### Partial Outage
Some features or regions are experiencing issues.

### Major Outage
Service is unavailable for most or all users.

### Maintenance
Scheduled maintenance is in progress.

## Notification Channels

Stay informed about service status:
- Status Page: status.acmecloud.io
- Email Alerts: Configure in account settings
- Slack Integration: Connect your workspace
- Webhook Notifications: For custom integrations

## Incident Response

### Response Time SLA

| Severity | Response Time |
|----------|---------------|
| Critical | 15 minutes |
| High | 1 hour |
| Medium | 4 hours |
| Low | 24 hours |

### Communication

During incidents, we provide:
- Initial acknowledgment within response SLA
- Updates every 30 minutes for critical issues
- Post-incident report within 5 business days

## Historical Uptime

| Service | Last 30 Days | Last 90 Days |
|---------|--------------|--------------|
| Compute | 99.95% | 99.97% |
| Storage | 99.99% | 99.99% |
| Database | 99.92% | 99.95% |
| API Gateway | 99.98% | 99.99% |

## Planned Maintenance

- Scheduled during low-traffic windows
- Announced 7 days in advance
- Enterprise customers receive 14 days notice
- Most maintenance is zero-downtime

## Checking Service Health

Use our telemetry API to check service health:
- Endpoint: `GET /api/telemetry/status`
- Returns current status of all services
- Includes latency and error rates
