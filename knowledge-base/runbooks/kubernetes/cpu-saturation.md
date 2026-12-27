---
id: RB-004
title: Kubernetes CPU Saturation and Throttling
version: "1.0.0"
category: kubernetes
incident_type: cpu_saturation
severity: warning
tags:
  - kubernetes
  - cpu
  - saturation
  - throttling
  - cfs
  - performance
  - resource-limit
related_alerts:
  - SREContainerHighCPU
  - CPUThrottlingHigh
diagnostic_tools:
  - list_pods
  - get_pod_details
  - get_pod_cpu_usage
  - get_container_cpu_throttling
  - get_pod_logs
  - list_deployments
  - get_active_alerts
  - get_alertmanager_alerts
approval_required: true
---

# Kubernetes CPU Saturation and Throttling

## Overview

CPU saturation occurs when workload demand approaches
or exceeds available CPU capacity.

CPU throttling occurs when CPU execution is restricted
by an enforced CPU quota.

A pod can remain Running and Ready while experiencing
significant CPU throttling.

## Symptoms

- CPU usage approaching configured limits.
- Elevated CPU throttling percentage.
- Increased application latency.
- Reduced request throughput.
- Possible application timeouts.
- CPU-related alerts.

## Possible Causes

- CPU-intensive application processing.
- Inefficient application algorithms.
- Unbounded processing loops.
- Excessive concurrent requests.
- Insufficient CPU limits.
- Infrastructure capacity constraints.

## Diagnostic Procedure

1. Identify CPU-related alerts.
2. Use list_pods to identify affected workloads.
3. Use get_pod_details to inspect CPU requests and limits.
4. Use get_pod_cpu_usage to retrieve CPU consumption.
5. Use get_container_cpu_throttling to inspect throttling.
6. Inspect application logs for relevant errors.
7. Assess deployment availability.
8. Correlate Prometheus and Alertmanager alerts.

## Root Cause Confirmation

- Compare CPU consumption with configured CPU limits.
- Correlate high utilization with throttling metrics.
- Determine whether the affected container remains ready.
- Investigate application demand and processing behavior.
- Distinguish current pods from historical metric series.

The throttled-period percentage represents the proportion
of measured CPU scheduling periods experiencing throttling.

It does not represent the percentage of CPU time lost.

High CPU usage alone does not confirm application latency.
Missing metrics do not establish zero usage or throttling.

## Remediation

For excessive application CPU consumption:

- Investigate inefficient processing.
- Correct unbounded processing loops.
- Optimize application execution where appropriate.

For insufficient CPU allocation:

- Assess workload demand and available capacity.
- Propose appropriate CPU requests and limits.

For increased legitimate traffic:

- Evaluate horizontal scaling.
- Consider approved autoscaling policies.
- Validate application and infrastructure capacity.

All changes require human approval.

## Recovery Verification

- CPU utilization returns to acceptable levels.
- CPU throttling decreases to acceptable levels.
- Deployment remains available.
- Application performance is verified where measurable.
- Relevant Prometheus and Alertmanager alerts resolve.
- Historical metric windows are distinguished from
  current workload behavior.

## Safety Constraints

- Do not remove CPU limits without capacity assessment.
- Do not assume Running and Ready means performant.
- Do not claim latency improvement without evidence.
- Do not interpret throttled periods as CPU time lost.
- Do not modify resources without human approval.

## Escalation Criteria

Escalate when:

- CPU saturation persists after remediation.
- Application profiling is required.
- Multiple workloads experience capacity constraints.
- Scaling cannot satisfy demand safely.
- Application performance remains degraded.
