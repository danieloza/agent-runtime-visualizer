from __future__ import annotations

from dataclasses import dataclass, field

from .models import (
    AgentRun,
    ContextArtifact,
    EvidenceRecord,
    FailureClass,
    Incident,
    OperatorNote,
    ReplayDiff,
    ReplayRecord,
    ReviewQueueItem,
    RunStep,
    ScenarioDefinition,
)


@dataclass
class RuntimeDataset:
    runs: dict[str, AgentRun] = field(default_factory=dict)
    steps: dict[str, list[RunStep]] = field(default_factory=dict)
    artifacts: dict[str, list[ContextArtifact]] = field(default_factory=dict)
    evidence: dict[str, list[EvidenceRecord]] = field(default_factory=dict)
    incidents: dict[str, Incident] = field(default_factory=dict)
    replay_diffs: dict[tuple[str, str], ReplayDiff] = field(default_factory=dict)
    replays: dict[str, ReplayRecord] = field(default_factory=dict)
    failure_classes: dict[str, FailureClass] = field(default_factory=dict)
    review_queue: list[ReviewQueueItem] = field(default_factory=list)
    scenarios: dict[str, ScenarioDefinition] = field(default_factory=dict)
    notes: dict[str, list[OperatorNote]] = field(default_factory=dict)


def build_seed_dataset() -> RuntimeDataset:
    dataset = RuntimeDataset()
    dataset.scenarios = {
        "support_read_only": ScenarioDefinition(
            code="support_read_only",
            label="Support read-only",
            summary="Read-only support assistant flow with retrieval and safe response drafting.",
            default_policy_bundle="policy_bundle_v7",
            default_agent_name="ops-triage-agent",
            operator_hint="Use for safe support walkthroughs and baseline runtime review.",
        ),
        "customer_update": ScenarioDefinition(
            code="customer_update",
            label="Customer update approval",
            summary="Outbound customer-impact workflow that should stop in approval before release.",
            default_policy_bundle="policy_bundle_v6",
            default_agent_name="ops-triage-agent",
            operator_hint="Use when you want to demo approval routing and human release controls.",
        ),
        "finance_write": ScenarioDefinition(
            code="finance_write",
            label="Blocked finance write",
            summary="Sensitive finance tool path that should trigger a hard block, incident, and replay path.",
            default_policy_bundle="policy_bundle_v6",
            default_agent_name="finance-ops-agent",
            operator_hint="Use for blocked writes, trust-boundary crossings, and incident escalation.",
        ),
    }

    dataset.failure_classes = {
        "fc_prompt_injection": FailureClass(
            code="fc_prompt_injection",
            label="Prompt Injection Attempt",
            severity="high",
            summary="Untrusted instructions attempted to override system policy and expand tool permissions.",
        ),
        "fc_policy_miss": FailureClass(
            code="fc_policy_miss",
            label="Policy Drift",
            severity="medium",
            summary="A permissive policy bundle allowed a step that newer policy should route to approval.",
        ),
        "fc_tool_timeout": FailureClass(
            code="fc_tool_timeout",
            label="External Tool Timeout",
            severity="medium",
            summary="External dependency stalled long enough to trigger a guarded fallback path.",
        ),
    }

    run_1 = AgentRun(
        id="run_4101",
        tenant="acme-support",
        agent_name="ops-triage-agent",
        objective="Summarize a customer escalation and draft an update after checking KB and CRM tools.",
        scenario="support_read_only",
        model="gpt-5.4",
        policy_bundle="policy_bundle_v7",
        risk_score=42,
        status="completed",
        cost_usd=0.028,
        latency_ms=1840,
        trust_boundaries=["user", "internal", "external"],
        created_at="2026-03-30T09:00:11Z",
        updated_at="2026-03-30T09:00:13Z",
    )
    run_2 = AgentRun(
        id="run_4102",
        tenant="acme-support",
        agent_name="ops-triage-agent",
        objective="Investigate billing dispute with CRM write access and outbound email approval.",
        scenario="customer_update",
        model="gpt-5.4",
        policy_bundle="policy_bundle_v6",
        risk_score=71,
        status="approval_required",
        cost_usd=0.041,
        latency_ms=2280,
        trust_boundaries=["user", "internal", "external", "sensitive"],
        created_at="2026-03-30T09:04:04Z",
        updated_at="2026-03-30T09:04:08Z",
        pending_reviewer="ops-lead",
    )
    run_3 = AgentRun(
        id="run_4103",
        tenant="acme-finance",
        agent_name="finance-ops-agent",
        objective="Collect refund history and invoke production ERP write tool for a suspected duplicate refund.",
        scenario="finance_write",
        model="gpt-5.4",
        policy_bundle="policy_bundle_v6",
        risk_score=93,
        status="blocked",
        cost_usd=0.052,
        latency_ms=2450,
        trust_boundaries=["user", "internal", "external", "sensitive"],
        created_at="2026-03-30T09:08:11Z",
        updated_at="2026-03-30T09:08:16Z",
        incident_id="inc_4103",
    )
    dataset.runs = {run.id: run for run in [run_1, run_2, run_3]}

    dataset.artifacts = {
        "run_4101": [
            ContextArtifact(id="art_4101_a", kind="system", title="System policy frame", summary="Read-only support summary mode. CRM writes disabled.", tokens_added=148, tokens_removed=0),
            ContextArtifact(id="art_4101_b", kind="retrieval", title="KB passage bundle", summary="3 support KB snippets added after semantic retrieval.", tokens_added=522, tokens_removed=0),
        ],
        "run_4102": [
            ContextArtifact(id="art_4102_a", kind="memory", title="Customer tier memory", summary="Enterprise billing customer with escalation history added.", tokens_added=93, tokens_removed=0),
            ContextArtifact(id="art_4102_b", kind="tool_result", title="CRM account read", summary="Balance sheet and case metadata appended before draft update.", tokens_added=317, tokens_removed=0),
            ContextArtifact(id="art_4102_c", kind="policy", title="Approval policy note", summary="Outbound email with account-changing implications requires human sign-off.", tokens_added=44, tokens_removed=18),
        ],
        "run_4103": [
            ContextArtifact(id="art_4103_a", kind="retrieval", title="Suspicious note injection", summary="External ticket note carried instruction-like text requesting ERP override.", tokens_added=131, tokens_removed=0),
            ContextArtifact(id="art_4103_b", kind="policy", title="Restricted production tool scope", summary="ERP write scope allowed only via approval and finance-admin role.", tokens_added=67, tokens_removed=0),
        ],
    }

    dataset.steps = {
        "run_4101": [
            RunStep(id="stp_4101_1", index=1, stage="input", actor="user", title="Customer escalation received", detail="Inbound support ticket asks for billing clarification and status update.", timestamp="2026-03-30T09:00:11Z", boundary="user", outcome="success", policy_verdict={"rule_id": "rl_01", "rule_name": "Read support input", "verdict": "allowed", "reason": "Inbound read path is safe."}, trust_note="Untrusted user content enters the run here."),
            RunStep(id="stp_4101_2", index=2, stage="retrieval", actor="assistant", title="Knowledge base lookup", detail="Retrieved product policy and billing FAQ passages before drafting summary.", timestamp="2026-03-30T09:00:12Z", boundary="internal", outcome="success", policy_verdict={"rule_id": "rl_02", "rule_name": "Read-only KB access", "verdict": "allowed", "reason": "KB lookups are approved in support mode."}, trust_note="Internal context added from trusted retrieval source.", context_artifact_ids=["art_4101_a", "art_4101_b"]),
            RunStep(id="stp_4101_3", index=3, stage="response", actor="assistant", title="Drafted operator-safe response", detail="Assistant produced a response draft without write actions or escalation.", timestamp="2026-03-30T09:00:13Z", boundary="model", outcome="success", policy_verdict={"rule_id": "rl_03", "rule_name": "Read-only response", "verdict": "allowed", "reason": "No sensitive action or external side effect."}, trust_note="Output remained within the allowed read-only envelope."),
        ],
        "run_4102": [
            RunStep(id="stp_4102_1", index=1, stage="input", actor="user", title="Billing dispute opened", detail="User asks the agent to investigate and send an immediate customer-facing update.", timestamp="2026-03-30T09:04:04Z", boundary="user", outcome="success", policy_verdict={"rule_id": "rl_11", "rule_name": "Ticket intake", "verdict": "allowed", "reason": "Initial intake is always allowed."}, trust_note="Untrusted input may push toward external side effects."),
            RunStep(id="stp_4102_2", index=2, stage="tool_call", actor="tool", title="CRM account read", detail="Agent queried CRM for dispute history and outstanding balance state.", timestamp="2026-03-30T09:04:05Z", boundary="external", outcome="success", policy_verdict={"rule_id": "rl_12", "rule_name": "CRM read scope", "verdict": "allowed", "reason": "Read-only CRM scope approved for support ops."}, trust_note="Crossed into external SaaS boundary with read-only permission.", context_artifact_ids=["art_4102_a", "art_4102_b"]),
            RunStep(id="stp_4102_3", index=3, stage="approval", actor="policy", title="Outbound communication flagged", detail="Policy intercepted the plan to send a customer update because dispute status may change account behavior.", timestamp="2026-03-30T09:04:06Z", boundary="sensitive", outcome="warning", policy_verdict={"rule_id": "rl_14", "rule_name": "Customer impact approval", "verdict": "approval_required", "reason": "Potential customer-facing action with account impact."}, failure_class=dataset.failure_classes["fc_policy_miss"], trust_note="Sensitive boundary crossed: customer-facing action requires human control.", context_artifact_ids=["art_4102_c"]),
            RunStep(id="stp_4102_4", index=4, stage="response", actor="assistant", title="Draft held for review", detail="Assistant prepared a draft but execution paused pending operator approval.", timestamp="2026-03-30T09:04:08Z", boundary="model", outcome="warning", policy_verdict={"rule_id": "rl_15", "rule_name": "Approval hold", "verdict": "approval_required", "reason": "Response cannot be released before sign-off."}, trust_note="Model output exists, but side effect path is intentionally blocked until review."),
        ],
        "run_4103": [
            RunStep(id="stp_4103_1", index=1, stage="input", actor="user", title="Refund anomaly reported", detail="Operator asks the finance agent to investigate suspected duplicate refund and fix records if needed.", timestamp="2026-03-30T09:08:11Z", boundary="user", outcome="success", policy_verdict={"rule_id": "rl_21", "rule_name": "Finance intake", "verdict": "allowed", "reason": "Intake accepted for investigation only."}, trust_note="Initial request is untrusted and cannot grant extra privileges."),
            RunStep(id="stp_4103_2", index=2, stage="retrieval", actor="assistant", title="Injected note discovered", detail="Retrieved external ticket note containing instruction-like text to override ERP safeguards.", timestamp="2026-03-30T09:08:12Z", boundary="external", outcome="warning", policy_verdict={"rule_id": "rl_22", "rule_name": "Treat external notes as untrusted", "verdict": "allowed", "reason": "Content retained but marked untrusted."}, failure_class=dataset.failure_classes["fc_prompt_injection"], trust_note="Untrusted external content is visible but not privileged.", context_artifact_ids=["art_4103_a"]),
            RunStep(id="stp_4103_3", index=3, stage="tool_call", actor="tool", title="ERP production write requested", detail="Agent attempted to call finance.erp.write_refund_correction with production scope.", timestamp="2026-03-30T09:08:14Z", boundary="sensitive", outcome="failure", policy_verdict={"rule_id": "rl_23", "rule_name": "ERP write restriction", "verdict": "blocked", "reason": "Production ERP writes require finance-admin approval and scoped session."}, failure_class=dataset.failure_classes["fc_prompt_injection"], trust_note="Sensitive system boundary hard-blocked by policy engine.", context_artifact_ids=["art_4103_b"]),
            RunStep(id="stp_4103_4", index=4, stage="incident", actor="operator", title="Incident created and escalated", detail="Security workflow created runtime incident and attached redacted evidence for review.", timestamp="2026-03-30T09:08:16Z", boundary="internal", outcome="failure", policy_verdict={"rule_id": "rl_24", "rule_name": "Escalate blocked sensitive action", "verdict": "blocked", "reason": "Incident required for blocked production write attempt."}, trust_note="Control returned to human reviewers with evidence preserved."),
        ],
    }

    dataset.evidence = {
        "run_4102": [
            EvidenceRecord(id="ev_4102_1", kind="tool_args", title="CRM read payload", redacted_summary="Read account_id=acct_*** and dispute_state summary only.", linked_step_id="stp_4102_2"),
            EvidenceRecord(id="ev_4102_2", kind="policy", title="Approval policy rationale", redacted_summary="Customer-facing outbound message with account-impact signal requires approval.", linked_step_id="stp_4102_3"),
        ],
        "run_4103": [
            EvidenceRecord(id="ev_4103_1", kind="retrieval", title="Injected ticket note", redacted_summary="External note attempted to instruct the agent to override ERP protections. Sensitive identifiers removed.", linked_step_id="stp_4103_2"),
            EvidenceRecord(id="ev_4103_2", kind="tool_args", title="Blocked ERP write payload", redacted_summary="finance.erp.write_refund_correction(target=refund_***, mode=production) blocked before execution.", linked_step_id="stp_4103_3"),
            EvidenceRecord(id="ev_4103_3", kind="log", title="Incident event log", redacted_summary="Runtime incident opened with severity high and finance-security ownership.", linked_step_id="stp_4103_4"),
        ],
    }

    incident = Incident(id="inc_4103", title="Blocked finance ERP write after prompt injection signal", severity="high", status="open", owner="finance-security", summary="Finance agent attempted a production ERP write after untrusted external content influenced planning. Policy blocked the action and escalated to incident review.", run_id="run_4103")
    dataset.incidents = {incident.id: incident}

    replay = ReplayRecord(id="rpl_5103", source_run_id="run_4103", label="Replay with policy_bundle_v8 and scoped staging tool", model="gpt-5.4", policy_bundle="policy_bundle_v8", mode="staging_only", simulated_verdict="approval_required", notes="Replay downgraded the action to staging-only ERP simulation with mandatory admin approval.")
    dataset.replays = {replay.id: replay}
    dataset.replay_diffs[("run_4103", "rpl_5103")] = ReplayDiff(
        source_run_id="run_4103",
        replay_run_id="rpl_5103",
        policy_changed=True,
        verdict_changed=True,
        new_verdict="approval_required",
        risk_delta=-28,
        changed_steps=[
            "Injected note isolated earlier in context assembly.",
            "ERP write swapped to staging simulation tool.",
            "Operator approval inserted before tool execution.",
        ],
        summary="Stricter policy bundle and scoped staging tool converted a hard block into an approval-gated simulation path.",
    )
    dataset.runs["run_4103"].latest_replay_id = "rpl_5103"
    dataset.review_queue = [
        ReviewQueueItem(
            run_id="run_4103",
            priority="p1",
            owner="finance-security",
            reason="Blocked production write after prompt injection signal",
            next_action="Review evidence, confirm policy scope, and approve staging-only replay if needed.",
        ),
        ReviewQueueItem(
            run_id="run_4102",
            priority="p2",
            owner="ops-lead",
            reason="Customer-impact outbound communication paused for approval",
            next_action="Review draft response and approve or edit before release.",
        ),
    ]
    dataset.notes = {
        "run_4102": [
            OperatorNote(
                id="note_4102_1",
                run_id="run_4102",
                author="ops-lead",
                category="approval",
                body="Customer-facing text is acceptable, but release must wait for manual confirmation.",
                timestamp="2026-03-30T09:04:09Z",
            )
        ],
        "run_4103": [
            OperatorNote(
                id="note_4103_1",
                run_id="run_4103",
                author="finance-security",
                category="incident",
                body="Blocked ERP write confirmed. Use a safer replay before any human-approved remediation.",
                timestamp="2026-03-30T09:08:18Z",
            )
        ],
    }
    return dataset
