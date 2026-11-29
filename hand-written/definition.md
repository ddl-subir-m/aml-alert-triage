---
# The AML alert triage agent on the Domino AG-UI SDK, as an agent folder of a ready-made agent (domino-agent-service ADR 0071): a loop
# written by hand on the model's SDK, with no framework. The folder has no code folder and no entry point, so the agent runs the
# ready-made Domino AG-UI SDK agent of its Environment (domino-agui, the helper library). `domino-agent deploy hand-written` registers
# it. langgraph/ and crewai/ are the same agent on the other two frameworks, and harness/ is the same triage on the harness lane. The
# data is fake.
# The fields are in domino-agent-service's docs/definition-file.md. The three framework folders differ only in `name`, `title`,
# `framework` and `environment`.
name: aml-alert-triage-hand-written
title: AML alert triage (Domino AG-UI SDK)
description: >-
  Triages one transaction monitoring alert: reads the alert, the customer's profile and transactions in the fake case-management
  system, then closes the alert, escalates it to a SAR case (a reviewer approves first), or asks the analyst. Fake data only.
lane: framework
framework: domino-agui       # no entry-point: the ready-made agent of the framework
client-tools:                # the agent doesn't run them: a call ends the AG-UI run, and its answer comes in a later AG-UI run
  - aml_close_alert
  - aml_escalate_to_sar      # for an escalation, after a reviewer's approval
model: sonnet                # model access: the identity's own grants (the default)
environment: agent-service-ddl-agui    # the default Domino AG-UI SDK Environment of the Domino test deployment. On another
                                       # deployment, write an Environment whose stack check passed:
                                       # `domino-agent environments --framework domino-agui`
limits:
  minutes: 30
  turns: 20
  wait-minutes: 0            # a question ends the Job at once, and the answer starts a new Job
identity: requester          # the agent acts as the analyst who starts the task
on-error: fail
access:
  project: read
  datasets: none
  attached: read
  other: none
inputs:
  - type: project            # each task names a project, so it runs as a Domino Job in that project
    required: true
tool-servers: [aml]          # the case-management system, with every tool. It must be on the tool server list
---
