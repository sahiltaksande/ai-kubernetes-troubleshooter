---
id: RB-010
title: Prometheus and Alertmanager Alert Correlation
version: "1.0.0"
category: observability
incident_type: alert_correlation
severity: warning
tags:
  - prometheus
  - alertmanager
  - alert
  - correlation
  - deduplication
  - inhibition
  - silence
related_alerts:
  - SREDeploymentUnavailable
  - SREPodCrashLoopBackOff
  - SREPodImagePullFailure
  - SREContainerFrequentRestarts
  - SREContainerHighCPU
  - SREContainerHighMemory
  - SREContainerOOMKilled
  - SREPodUnschedulable
  - SREPodRunningNotReady
diagnostic_tools:
  - get_active_alerts
  - get_alertmanager_alerts
  - get_alert_groups
  - list_pods
  - get_pod_details
  - get_pod_events
  - list_deployments
approval_required: true
---

# Prometheus and Alertmanager Alert Correlation

## Overview

A single infrastructure or application failure can
generate multiple related monitoring alerts.

Alert correlation groups related symptoms while
preserving the individual supporting evidence.

## Symptoms

- Multiple alerts affect the same workload.
- Deployment and pod alerts fire together.
- Restart and termination alerts overlap.
- Alerts remain visible after workload replacement.
- Alerts may be silenced, inhibited or muted.

## Possible Causes

- Multiple rules detect different symptoms of one failure.
- A shared dependency affects several workloads.
- Historical metric evaluation windows.
- Alert evaluation or delivery delays.
- Independent incidents occur simultaneously.
- Alertmanager grouping or inhibition configuration.

## Diagnostic Procedure

1. Retrieve current Prometheus alerts.
2. Retrieve current Alertmanager alerts.
3. Retrieve Alertmanager alert groups when useful.
4. Compare namespace, workload and container labels.
5. Compare resource identity and alert timestamps.
6. Inspect current pod and deployment state.
7. Correlate alerts with Kubernetes events.
8. Distinguish active, pending and suppressed alerts
   when those states are available.
9. Identify related symptoms and independent incidents.

## Root Cause Confirmation

Multiple correlated alerts do not independently prove
the underlying root cause.

Examples of potentially related alerts:

- OOMKilled, frequent restarts and CrashLoopBackOff.
- Image pull failure and deployment unavailability.
- Unschedulable pod and deployment unavailability.
- Running but NotReady and deployment unavailability.

Confirm relationships using workload identity and
live diagnostic evidence.

Do not interpret every alert pod label as the affected
application pod. Some labels identify metric exporters.

Alertmanager fingerprints identify alert label sets,
not necessarily complete incident identities.

## Remediation

- Investigate the underlying operational failure.
- Avoid duplicate remediation proposals for related alerts.
- Preserve individual alerts as supporting evidence.
- Recommend alert rule improvements only when justified.
- Obtain approval before changing alerting configuration.

Do not silence alerts as a substitute for fixing incidents.

## Recovery Verification

- Current affected workloads satisfy recovery conditions.
- Relevant Prometheus alerts are no longer firing.
- Relevant Alertmanager alerts are resolved.
- Historical alerts are distinguished from current alerts.
- Suppressed alerts are not classified as resolved.
- Independent incidents remain separately tracked.

## Safety Constraints

- Do not modify monitoring rules without approval.
- Do not suppress alerts to manufacture recovery.
- Do not infer root cause from alert names alone.
- Do not merge unrelated incidents solely by namespace.
- Do not assume missing alerts establish application health.
- Do not treat monitoring notifications as authorization.

## Escalation Criteria

Escalate when:

- Multiple critical workloads are affected.
- Alert volume prevents reliable incident identification.
- Prometheus and Alertmanager evidence is inconsistent.
- Monitoring data is missing or unreliable.
- Alert correlation cannot establish incident boundaries.
