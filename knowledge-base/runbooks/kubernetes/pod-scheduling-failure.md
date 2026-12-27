---
id: RB-005
title: Kubernetes Pod Scheduling Failure
version: "1.0.0"
category: kubernetes
incident_type: pod_scheduling_failure
severity: warning
tags:
  - kubernetes
  - pending
  - unschedulable
  - scheduler
  - resource-request
  - taints
  - affinity
related_alerts:
  - SREPodUnschedulable
  - SREDeploymentUnavailable
diagnostic_tools:
  - list_pods
  - get_pod_details
  - get_pod_events
  - list_deployments
  - get_active_alerts
  - get_alertmanager_alerts
approval_required: true
---

# Kubernetes Pod Scheduling Failure

## Overview

A scheduling failure occurs when the Kubernetes scheduler
cannot assign a pod to an eligible node.

A Pending pod is not necessarily unschedulable.
Pending pods may also be waiting for container setup.

## Symptoms

- Pod remains Pending.
- Pod has no assigned node.
- PodScheduled condition is False.
- Unschedulable condition reason.
- FailedScheduling events.
- Deployment has unavailable replicas.

## Possible Causes

- Insufficient allocatable CPU.
- Insufficient allocatable memory.
- Untolerated node taints.
- Unsatisfied node affinity or selectors.
- Unsatisfied pod affinity or anti-affinity.
- Storage topology or volume binding constraints.
- Node capacity or availability limitations.
- Scheduling constraints involving topology spread.

## Diagnostic Procedure

1. Identify scheduling-related alerts.
2. Use list_pods to identify Pending pods.
3. Use get_pod_details to inspect resource requests
   and scheduling conditions.
4. Use get_pod_events to retrieve FailedScheduling events.
5. Use list_deployments to assess availability.
6. Correlate relevant Alertmanager alerts.
7. Identify all scheduling constraints reported by
   the scheduler.

## Root Cause Confirmation

- Insufficient CPU indicates that eligible nodes cannot
  satisfy the pod's CPU request under current constraints.
- Insufficient memory indicates an unsatisfied memory request.
- Untolerated taints indicate node eligibility restrictions.
- Affinity errors indicate unsatisfied placement constraints.
- Volume binding errors require storage investigation.

Scheduling decisions depend on resource requests and
placement constraints, not just current CPU usage.

Multiple scheduling constraints may exist simultaneously.

Do not claim node-level capacity was inspected when
node diagnostics are unavailable.

## Remediation

For excessive resource requests:

- Validate actual workload resource requirements.
- Propose appropriate resource requests.
- Assess eligible infrastructure capacity.

For insufficient cluster capacity:

- Evaluate approved node scaling.
- Consider suitable node instance types.

For placement constraints:

- Review intended scheduling policies.
- Correct invalid selectors or affinity rules.
- Add tolerations only when operationally justified.

For storage constraints:

- Review storage class and volume binding requirements.
- Correct approved storage configuration.

All modifications require human approval.

## Recovery Verification

- Pod receives a node assignment.
- PodScheduled condition becomes True.
- Container starts successfully.
- Pod becomes Ready.
- Deployment reaches desired available replicas.
- No new FailedScheduling events occur.
- Relevant Prometheus and Alertmanager alerts resolve.

## Safety Constraints

- Do not remove node taints indiscriminately.
- Do not reduce requests below safe workload requirements.
- Do not bypass intended workload isolation.
- Do not claim node capacity evidence without collecting it.
- Do not modify cluster resources without human approval.

## Escalation Criteria

Escalate when:

- No eligible nodes can satisfy workload requirements.
- Infrastructure scaling is required.
- Scheduling policies conflict with workload requirements.
- Storage topology constraints cannot be resolved safely.
- Additional node-level diagnostics are required.
