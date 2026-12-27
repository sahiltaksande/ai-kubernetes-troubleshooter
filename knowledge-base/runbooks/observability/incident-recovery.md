---
id: RB-008
title: Incident Recovery Verification
version: "1.0.0"
category: observability
incident_type: incident_recovery
severity: info
tags:
  - recovery
  - verification
  - remediation
  - health-check
  - resolved
  - monitoring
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
  - list_deployments
  - list_statefulsets
  - list_pods
  - get_pod_details
  - get_pod_events
  - get_pod_logs
  - get_pod_cpu_usage
  - get_pod_memory_usage
  - get_container_cpu_throttling
  - get_active_alerts
  - get_alertmanager_alerts
approval_required: true
---

# Incident Recovery Verification

## Overview

Recovery verification determines whether an incident
has resolved following remediation or natural recovery.

Successful execution of a remediation action does not
establish successful incident recovery.

## Symptoms

- A previously affected workload has been remediated.
- Replacement pods may have been created.
- Current workload status may appear healthy.
- Historical alerts or metrics may remain visible.
- Incident-specific verification is required.

## Possible Causes

Reasons why an incident may remain unresolved include:

- Incomplete remediation.
- Incorrect remediation.
- Persistent application defects.
- Remaining dependency failures.
- Infrastructure constraints.
- Monitoring evaluation delays.
- Historical metric series from replaced pods.

## Diagnostic Procedure

1. Identify the previously affected workload.
2. Inspect current deployment or StatefulSet availability.
3. Inspect current pod and container readiness.
4. Inspect incident-specific metrics, logs and events.
5. Retrieve current Prometheus alerts.
6. Retrieve current Alertmanager alerts.
7. Distinguish current resources from replaced resources.
8. Verify incident-specific recovery conditions.
9. Disclose unavailable or unverified checks.

## Root Cause Confirmation

Recovery verification does not automatically confirm
the original incident root cause.

Use previous incident evidence when available.

Do not invent historical causes from current healthy
workload conditions.

Classify recovery independently from root cause certainty.

## Remediation

If recovery is incomplete:

- Identify the remaining failed recovery condition.
- Investigate the underlying unresolved issue.
- Recommend additional targeted remediation.
- Obtain human approval before making further changes.

If recovery is confirmed:

- Avoid unnecessary infrastructure modifications.
- Continue observation for an appropriate period.
- Preserve incident evidence for review.

## Recovery Verification

For image pull failures:

- Container starts successfully and becomes ready.
- No new image pull failure events occur.

For CrashLoopBackOff:

- Restart count remains stable.
- Application initialization succeeds.

For OOMKilled:

- No new OOM-related terminations occur.
- Memory consumption remains within acceptable bounds.

For CPU saturation:

- CPU consumption and throttling return to acceptable levels.
- Application performance is verified where measurable.

For scheduling failures:

- Pod is assigned to an eligible node.
- Pod starts and becomes ready.

For readiness failures:

- Readiness conditions become True.
- Probe responses succeed.
- Service endpoint and connectivity checks pass where available.

For all incidents:

- Relevant workload availability is restored.
- Incident-specific alerts resolve.
- Historical failures are distinguished from current failures.

Use partially_recovered when some required recovery
conditions remain unsatisfied.

Use unknown when evidence is insufficient to determine
the recovery state.

## Safety Constraints

- Do not equate alert suppression with recovery.
- Do not equate missing metrics with healthy metrics.
- Do not assume Ready means acceptable performance.
- Do not claim verification of checks not performed.
- Do not claim sustained recovery from one observation.
- Do not recommend unnecessary changes after recovery.

## Escalation Criteria

Escalate when:

- The incident recurs after remediation.
- Critical recovery conditions remain unsatisfied.
- Monitoring data is unavailable or unreliable.
- Additional remediation exceeds authorized permissions.
- Available evidence cannot establish recovery.
