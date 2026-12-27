---
id: RB-007
title: Kubernetes Deployment Unavailability
version: "1.0.0"
category: kubernetes
incident_type: deployment_unavailability
severity: critical
tags:
  - kubernetes
  - deployment
  - availability
  - replicas
  - rollout
  - service
related_alerts:
  - SREDeploymentUnavailable
  - SREPodRunningNotReady
diagnostic_tools:
  - list_deployments
  - list_pods
  - get_pod_details
  - get_pod_events
  - get_pod_logs
  - get_active_alerts
  - get_alertmanager_alerts
approval_required: true
---

# Kubernetes Deployment Unavailability

## Overview

Deployment unavailability occurs when the number of
available replicas is below the desired replica count.

It is an availability symptom rather than a root cause.

## Symptoms

- Available replicas below desired replicas.
- Unavailable deployment replicas.
- Pods failing to start or become ready.
- Reduced application serving capacity.
- Deployment availability alerts.

## Possible Causes

- Container image pull failures.
- Application startup failures.
- Scheduling constraints.
- Readiness probe failures.
- Resource exhaustion.
- Failed application rollout.
- Unavailable application dependencies.

## Diagnostic Procedure

1. Use list_deployments to identify unavailable deployments.
2. Compare desired, ready and available replica counts.
3. Use list_pods to identify affected pods.
4. Inspect pod conditions and container states.
5. Retrieve relevant Kubernetes events.
6. Inspect current or previous container logs as appropriate.
7. Correlate Prometheus and Alertmanager alerts.
8. Identify the underlying incident type.
9. Follow the corresponding incident-specific runbook.

## Root Cause Confirmation

Deployment unavailability alone does not establish
the underlying failure mechanism.

Correlate unavailable replicas with pod-level evidence.

Distinguish temporary rollout transitions from
persistent deployment failures.

Do not assume all pods with similar names belong to
the same deployment without sufficient evidence.

## Remediation

- Resolve the underlying pod or application failure.
- Restore verified application configuration.
- Consider rollback to a known healthy release when
  evidence supports a failed rollout.
- Evaluate capacity before proposing additional replicas.
- Apply changes through the approved deployment workflow.

All modifications require human approval.

## Recovery Verification

- Desired and available replica counts match.
- Expected application pods are Running and Ready.
- Relevant container restart counts remain stable.
- No new incident-related failure events occur.
- Prometheus and Alertmanager alerts resolve.
- Service connectivity is verified where applicable.
- Application functionality is verified separately.

## Safety Constraints

- Do not scale replicas blindly.
- Do not delete deployments to resolve availability symptoms.
- Do not roll back without identifying a suitable release.
- Do not claim application health from replica counts alone.
- Do not modify workloads without approval.

## Escalation Criteria

Escalate when:

- All replicas are unavailable.
- Multiple critical deployments are affected.
- No verified healthy release is available.
- Infrastructure capacity prevents recovery.
- The underlying failure cannot be confirmed.
