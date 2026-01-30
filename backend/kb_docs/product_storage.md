# AcmeCloud Storage Services

## Overview

AcmeCloud Storage provides durable, scalable object storage for all your data needs.

## Storage Classes

### Standard Storage
- High-performance, frequently accessed data
- 99.99% availability
- $0.023 per GB/month
- No minimum storage duration

### Infrequent Access
- Data accessed less than once per month
- 99.9% availability
- $0.0125 per GB/month
- 30-day minimum storage duration

### Archive Storage
- Long-term data archival
- 99.9% availability
- $0.004 per GB/month
- 90-day minimum storage duration
- Retrieval time: 3-5 hours

## Features

### Versioning
- Keep multiple versions of objects
- Protect against accidental deletion
- Easy rollback to previous versions

### Lifecycle Policies
- Automatically transition objects between storage classes
- Set expiration rules for objects
- Reduce storage costs automatically

### Replication
- Cross-region replication for disaster recovery
- Same-region replication for compliance
- Real-time replication with minimal latency

## Security

- Server-side encryption (SSE) by default
- Customer-managed keys (CMK) available
- Access logging and monitoring
- Bucket policies and ACLs

## Quotas and Limits

| Limit | Value |
|-------|-------|
| Max object size | 5TB |
| Max objects per bucket | Unlimited |
| Max buckets per account | 100 |
| Max metadata per object | 2KB |

## Data Transfer Pricing

- Ingress: Free
- Egress to Internet: $0.09/GB (first 10TB)
- Cross-region transfer: $0.02/GB
- Same-region transfer: Free
