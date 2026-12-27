---
id: RB-002
title: Kubernetes CrashLoopBackOff
version: "1.0.0"
category: kubernetes
incident_type: crashloop_backoff
severity: critical
tags:
  - kubernetes
  - crashloopbackoff
  - container-restart
  - application-crash
  - configuration
related_alerts:
  - SREPodCrashLoopBackOff
  - SREContainerFrequentRestarts
  - SREDeploymentUnavailable
diagnostic_tools:
  - list_pods
  - get_pod_details
  - get_pod_events
  - get_pod_logs
  - list_deployments
  - get_active_alerts
  - get_alertmanager_alerts
approval_required: true
---

# Kubernetes CrashLoopBackOff

## Overview

CrashLoopBackOff indicates that a container repeatedly
terminates and Kubernetes delays subsequent restart attempts.

It is a symptom rather than a confirmed root cause.

## Symptoms

- Container waiting with CrashLoopBackOff.
- Increasing container restart count.
- Application startup failures.
- Deployment replicas unavailable.
- Kubernetes BackOff events.

## Possible Causes

- Missing environment variables.
- Invalid application configuration.
- Unavailable application dependencies.
- Application exceptions.
- Incorrect startup command or arguments.
- Memory exhaustion.
- Failed liveness or startup probes.
- Filesystem or permission errors.

## Diagnostic Procedure

1. Use get_active_alerts to identify affected workloads.
2. Use list_pods to inspect container state and restarts.
3. Use get_pod_details to inspect termination reasons,
   exit codes, resource limits and pod conditions.
4. Use get_pod_logs with previous=true to inspect
   the previously terminated container.
5. Retrieve current logs when available.
6. Use get_pod_events to identify restart-related events.
7. Use list_deployments to assess availability.
8. Correlate relevant Alertmanager alerts.

## Root Cause Confirmation

- Explicit missing configuration errors support a
  configuration-related root cause.
- Application stack traces may identify startup failures.
- OOMKilled termination requires memory investigation.
- Exit code 137 alone does not confirm OOMKilled.
- Exit code 1 alone does not identify the root cause.
- Probe-related restart events require probe investigation.

Confirm the cause using current diagnostic evidence.

## Remediation

For missing configuration:

- Identify the required configuration parameter.
- Restore the approved configuration source.
- Validate configuration before deployment.

For application exceptions:

- Identify the failing application component.
- Correct the application or roll back to a verified
  healthy release through the approved workflow.

For dependency failures:

- Verify dependency availability and connectivity.
- Restore the required dependency safely.

For resource or probe failures:

- Follow the corresponding resource or probe runbook.

All changes require human approval.

## Recovery Verification

- Replacement pod becomes Running and Ready.
- Restart count remains stable during observation.
- Application startup logs show successful initialization.
- Deployment reaches desired available replicas.
- Relevant Prometheus and Alertmanager alerts resolve.
- Application functionality is verified where possible.

## Safety Constraints

- Do not expose credentials in logs or reports.
- Do not repeatedly restart containers as a permanent fix.
- Do not disable probes without an approved justification.
- Do not modify workloads without human approval.
- Do not assume historical termination reasons are current.

## Escalation Criteria

Escalate when:

- Multiple workloads repeatedly crash.
- Application defects require developer intervention.
- Required configuration cannot be restored safely.
- Dependencies remain unavailable.
- The underlying cause cannot be confirmed.
