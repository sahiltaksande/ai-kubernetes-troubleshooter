---
id: RB-003
title: Kubernetes Container OOMKilled
version: "1.0.0"
category: kubernetes
incident_type: oom_killed
severity: critical
tags:
  - kubernetes
  - oomkilled
  - memory
  - memory-limit
  - container-restart
  - memory-leak
related_alerts:
  - SREContainerOOMKilled
  - SREContainerHighMemory
  - SREContainerFrequentRestarts
  - SREPodCrashLoopBackOff
  - SREDeploymentUnavailable
diagnostic_tools:
  - list_pods
  - get_pod_details
  - get_pod_events
  - get_pod_logs
  - get_pod_memory_usage
  - list_deployments
  - get_active_alerts
  - get_alertmanager_alerts
approval_required: true
---

# Kubernetes Container OOMKilled

## Overview

OOMKilled indicates that a container process was terminated
by an out-of-memory mechanism.

The investigation must distinguish container memory limit
exhaustion from broader node memory pressure.

## Symptoms

- Current or previous termination reason OOMKilled.
- Increasing container restart count.
- Memory usage approaching configured limits.
- Possible CrashLoopBackOff.
- Reduced deployment availability.

## Possible Causes

- Application memory leak.
- Insufficient container memory limit.
- Excessive concurrent requests.
- Unbounded caching or data processing.
- Large temporary memory allocations.
- Node-level memory exhaustion.

## Diagnostic Procedure

1. Identify affected workloads using get_active_alerts.
2. Inspect container state using list_pods.
3. Use get_pod_details to inspect termination reasons,
   exit codes and memory requests and limits.
4. Retrieve available memory metrics.
5. Inspect previous container logs.
6. Inspect Kubernetes events.
7. Assess deployment availability.
8. Correlate relevant Alertmanager alerts.

## Root Cause Confirmation

- OOMKilled termination confirms an OOM-related termination.
- Exit code 137 without an OOMKilled reason is insufficient.
- Correlate termination timestamps with memory usage.
- Compare memory consumption with configured limits.
- Sustained memory growth may suggest a memory leak.
- Missing memory samples do not establish zero usage.
- Historical OOMKilled reasons do not prove an active failure.

Do not confirm a memory leak without supporting evidence.

## Remediation

For insufficient memory allocation:

- Determine the workload's expected memory requirements.
- Assess available infrastructure capacity.
- Propose appropriate requests and limits.

For suspected memory leaks:

- Investigate application memory allocation behavior.
- Correct unbounded memory growth.
- Consider rollback to a verified healthy release.

For excessive workload demand:

- Investigate concurrency and request patterns.
- Consider approved scaling or workload controls.

Increasing the memory limit alone is not a permanent
solution for unbounded memory growth.

## Recovery Verification

- Replacement pod becomes Running and Ready.
- No new OOMKilled terminations occur.
- Restart count remains stable.
- Memory consumption remains within acceptable bounds.
- Deployment reaches desired available replicas.
- Relevant Prometheus and Alertmanager alerts resolve.
- Observe memory behavior under representative workload.

## Safety Constraints

- Do not remove memory limits indiscriminately.
- Do not increase limits without capacity assessment.
- Do not confuse historical termination with current failure.
- Do not interpret missing metrics as healthy usage.
- All infrastructure modifications require human approval.

## Escalation Criteria

Escalate when:

- Memory consumption continues growing after remediation.
- Multiple workloads experience memory exhaustion.
- Node-level memory pressure is suspected.
- Application profiling is required.
- Safe resource allocation cannot be determined.
