---
id: RB-006
title: Kubernetes Readiness Probe Failure
version: "1.0.0"
category: kubernetes
incident_type: readiness_probe_failure
severity: warning
tags:
  - kubernetes
  - readiness
  - probe
  - http-404
  - http-503
  - endpoint
  - service
  - containers-not-ready
related_alerts:
  - SREPodRunningNotReady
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

# Kubernetes Readiness Probe Failure

## Overview

Readiness probes determine whether a container is ready
to receive application traffic.

A failed readiness probe can leave a pod Running but
NotReady without restarting its containers.

Unready endpoints are normally excluded from Service
traffic, subject to Service configuration.

## Symptoms

- Pod is Running but not Ready.
- ContainersReady condition is False.
- Unhealthy events report readiness probe failures.
- Deployment has unavailable replicas.
- Service endpoints may become unavailable.
- Readiness-related alerts are firing.

## Possible Causes

- Incorrect HTTP probe path.
- Incorrect probe port.
- Missing application health endpoint.
- Application startup delay.
- Dependency availability failure.
- Application response timeout.
- Application health check returns an error.
- Resource saturation affecting health checks.

## Diagnostic Procedure

1. Identify relevant Prometheus alerts.
2. Use list_pods to inspect readiness and restart counts.
3. Use get_pod_details to inspect pod conditions.
4. Use get_pod_events to identify probe failure messages.
5. Use get_pod_logs to inspect application responses.
6. Use list_deployments to assess availability.
7. Correlate Alertmanager alerts.
8. Request authorized probe configuration and EndpointSlice
   inspection when required and unavailable through MCP.

## Root Cause Confirmation

- HTTP 404 suggests an incorrect or unavailable probe path.
- HTTP 503 may indicate application or dependency unavailability.
- Connection refused may indicate an incorrect port or
  application listener failure.
- Timeout may indicate slow responses or connectivity issues.

Correlate Kubernetes probe events with application logs.

For example, repeated kube-probe requests returning HTTP
404 for a missing application path support an endpoint
configuration mismatch.

Do not invent the configured probe path when neither
configuration nor logs provide it.

Readiness probe failures alone do not cause container
restarts. Distinguish readiness from liveness and startup
probe behavior.

## Remediation

For an incorrect probe path or port:

- Verify the intended application readiness endpoint.
- Correct the probe configuration in the deployment source.

For missing health endpoints:

- Implement an appropriate readiness endpoint.
- Ensure the endpoint reflects actual readiness.

For slow application startup:

- Investigate initialization requirements.
- Evaluate startup probe configuration where appropriate.

For dependency or resource failures:

- Resolve the underlying dependency or resource problem.

Do not replace a meaningful readiness check with an
unconditional successful response.

All modifications require human approval.

## Recovery Verification

- Pod becomes Running and Ready.
- ContainersReady and Ready conditions become True.
- Deployment reaches desired available replicas.
- Application logs show successful readiness responses.
- EndpointSlice conditions confirm endpoint readiness.
- Service connectivity is verified from inside the cluster.
- Relevant Prometheus and Alertmanager alerts resolve.
- External availability is verified separately when required.

## Safety Constraints

- Do not disable readiness probes to conceal failures.
- Do not assume zero restarts means healthy availability.
- Do not confuse readiness and liveness probes.
- Do not claim Service connectivity from probe success alone.
- Do not claim EndpointSlice verification without evidence.
- Do not modify workloads without human approval.

## Escalation Criteria

Escalate when:

- All available replicas become unready.
- Application dependencies remain unavailable.
- Probe configuration cannot be validated.
- Service connectivity remains unavailable after recovery.
- Application health endpoint changes require developer action.
