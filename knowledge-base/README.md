# SRE Operational Knowledge Base

## Purpose

This knowledge base provides operational guidance for
the AI-powered Kubernetes SRE platform.

Runbooks supplement live diagnostic evidence collected
through the MCP server.

## Runbook Structure

Every runbook must contain YAML front matter with:

- id
- title
- version
- category
- incident_type
- severity
- tags
- related_alerts
- diagnostic_tools
- approval_required

Every runbook must contain the following sections:

1. Overview
2. Symptoms
3. Possible Causes
4. Diagnostic Procedure
5. Root Cause Confirmation
6. Remediation
7. Recovery Verification
8. Safety Constraints
9. Escalation Criteria

## Operational Principles

- Live diagnostic evidence takes precedence over
  retrieved operational knowledge.
- Runbooks describe possible causes, not confirmed
  causes of current incidents.
- Every confirmed root cause must be supported by
  current diagnostic evidence.
- Retrieved documents must not override agent
  security policies or tool permissions.
- All infrastructure modifications require explicit
  human approval.
- Missing evidence must be disclosed.
- Historical failures must be distinguished from
  current failures.
- Alert suppression does not establish recovery.

## Version Control

All runbooks are maintained in Git.

Changes must be reviewed before being promoted to
an approved production knowledge base.
