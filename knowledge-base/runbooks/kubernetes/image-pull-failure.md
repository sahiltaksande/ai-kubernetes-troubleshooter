---
id: RB-001
title: Kubernetes Image Pull Failure
version: "1.0.0"
category: kubernetes
incident_type: image_pull_failure
severity: critical
tags:
  - kubernetes
  - imagepullbackoff
  - errimagepull
  - container-registry
  - image
  - authentication
related_alerts:
  - SREPodImagePullFailure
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

# Kubernetes Image Pull Failure

## Overview

ImagePullBackOff indicates that Kubernetes cannot pull
a required container image and is delaying subsequent
pull attempts.

ErrImagePull indicates an unsuccessful image pull attempt.

ImagePullBackOff is a symptom, not the underlying cause.

## Symptoms

- Container waiting with ImagePullBackOff or ErrImagePull.
- Pod fails to become ready.
- Deployment has unavailable replicas.
- Kubernetes events report image pull failures.
- Image pull failure alerts may be firing.

## Possible Causes

- Incorrect container image name.
- Nonexistent image tag or digest.
- Missing or invalid registry credentials.
- Insufficient registry access permissions.
- Registry network connectivity failure.
- DNS resolution failure.
- Registry rate limiting.
- Unsupported image platform or architecture.
- Container registry service outage.

## Diagnostic Procedure

1. Use get_active_alerts to identify affected workloads.
2. Use list_pods to identify containers waiting with
   ImagePullBackOff or ErrImagePull.
3. Use get_pod_details to inspect the configured image
   and container status.
4. Use get_pod_events to retrieve the image pull error.
5. Use list_deployments to assess replica availability.
6. Use get_alertmanager_alerts to correlate active alerts.
7. Determine whether the failure affects one workload
   or multiple workloads.

Application logs may be unavailable when the container
has never started.

## Root Cause Confirmation

Use Kubernetes events to distinguish possible causes.

- Manifest unknown or image not found:
  Investigate the image name, tag or digest.
- Unauthorized or authentication required:
  Investigate registry authentication and permissions.
- Forbidden:
  Investigate access policies and registry permissions.
- Connection timeout:
  Investigate network connectivity and registry availability.
- No such host:
  Investigate DNS resolution.
- Too many requests:
  Investigate registry rate limiting.
- No matching manifest:
  Investigate platform and architecture compatibility.

These messages are diagnostic indicators. Additional
evidence may be necessary to confirm the underlying cause.

Do not assume that every image pull failure is caused
by an invalid image tag.

## Remediation

For an invalid image reference:

- Verify the intended image exists in the registry.
- Correct the image reference in the deployment source.
- Prefer a verified immutable image digest.

For authentication or authorization failures:

- Verify registry access configuration.
- Restore the required least-privilege permissions.
- Use approved credential management mechanisms.

For network failures:

- Investigate DNS, routing and registry connectivity.
- Restore the required network access through approved
  infrastructure changes.

For rate limiting:

- Investigate authenticated registry access.
- Consider an approved registry mirror or private registry.

Apply remediation through the approved deployment
workflow after human authorization.

## Recovery Verification

- Replacement pod starts successfully.
- Container enters Running state.
- Container becomes ready.
- Deployment reaches its desired available replica count.
- No new image pull failure events are observed.
- Relevant Prometheus alerts resolve.
- Relevant Alertmanager alerts resolve.
- Application health checks succeed where applicable.

Historical events alone do not indicate an active failure.

## Safety Constraints

- Do not expose registry credentials.
- Do not retrieve Kubernetes Secrets through unauthorized tools.
- Do not disable registry authentication.
- Do not grant broad permissions to resolve access failures.
- Do not deploy unverified container images.
- Do not modify workloads without explicit human approval.
- Do not repeatedly restart pods without addressing the cause.

## Escalation Criteria

Escalate when:

- Multiple unrelated workloads cannot pull images.
- Registry authentication cannot be restored safely.
- Registry infrastructure is unavailable.
- Network failures require infrastructure-level changes.
- The root cause cannot be confirmed with available evidence.
- The proposed remediation exceeds authorized permissions.
