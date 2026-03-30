from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from .models import (
    ActivityEvent,
    AgentRun,
    ApprovalDecisionRequest,
    ComparisonMatrixCell,
    ContextArtifact,
    CreateRunRequest,
    DashboardPayload,
    EvidenceRecord,
    FailureClass,
    Incident,
    IncidentActionRequest,
    OperatorNote,
    OperatorNoteRequest,
    OperatorReport,
    OverviewSummary,
    PolicyVerdict,
    QueueSummaryItem,
    ReplayDiff,
    ReplayLaunchRequest,
    ReplayMode,
    ReplayRecord,
    ReviewQueueItem,
    RunComparison,
    RunStep,
    ScenarioDefinition,
)
from .repository import RuntimeDataset, build_seed_dataset


@dataclass
class RuntimeService:
    dataset: RuntimeDataset

    @classmethod
    def seeded(cls) -> "RuntimeService":
        return cls(dataset=build_seed_dataset())

    def health(self) -> dict[str, object]:
        return {
            "service": "agent-runtime-visualizer",
            "runs": len(self.dataset.runs),
            "incidents": len(self.dataset.incidents),
            "replays": len(self.dataset.replays),
            "failure_classes": len(self.dataset.failure_classes),
            "review_queue": len(self.dataset.review_queue),
            "scenarios": len(self.dataset.scenarios),
        }

    def dashboard_payload(self) -> DashboardPayload:
        return DashboardPayload(
            runs=self.list_runs(),
            incidents=self.list_incidents(),
            failure_classes=self.list_failure_classes(),
        )

    def list_scenarios(self) -> list[ScenarioDefinition]:
        return list(self.dataset.scenarios.values())

    def summary(self) -> OverviewSummary:
        boundary_counts: dict[str, int] = {}
        for run in self.dataset.runs.values():
            for boundary in run.trust_boundaries:
                boundary_counts[boundary] = boundary_counts.get(boundary, 0) + 1
        highest_risk = max(self.dataset.runs.values(), key=lambda run: run.risk_score)
        return OverviewSummary(
            total_runs=len(self.dataset.runs),
            runs_requiring_attention=sum(1 for run in self.dataset.runs.values() if run.status != "completed"),
            total_incidents=len(self.dataset.incidents),
            highest_risk_run_id=highest_risk.id,
            boundary_counts=boundary_counts,
            failure_taxonomy=self.list_failure_classes(),
        )

    def list_runs(self) -> list[AgentRun]:
        return list(self.dataset.runs.values())[::-1]

    def get_run(self, run_id: str) -> AgentRun:
        return self.dataset.runs[run_id]

    def get_steps(self, run_id: str) -> list[RunStep]:
        return self.dataset.steps[run_id]

    def get_artifacts(self, run_id: str) -> list[ContextArtifact]:
        return self.dataset.artifacts.get(run_id, [])

    def get_evidence(self, run_id: str) -> list[EvidenceRecord]:
        return self.dataset.evidence.get(run_id, [])

    def get_incident_for_run(self, run_id: str) -> Incident | None:
        run = self.get_run(run_id)
        if not run.incident_id:
            return None
        return self.dataset.incidents[run.incident_id]

    def list_incidents(self) -> list[Incident]:
        return list(self.dataset.incidents.values())

    def list_failure_classes(self) -> list[FailureClass]:
        return list(self.dataset.failure_classes.values())

    def list_review_queue(self) -> list[ReviewQueueItem]:
        return self.dataset.review_queue

    def queue_summary(self) -> list[QueueSummaryItem]:
        by_owner: dict[str, list[ReviewQueueItem]] = {}
        for item in self.dataset.review_queue:
            by_owner.setdefault(item.owner, []).append(item)
        summary: list[QueueSummaryItem] = []
        for owner, items in by_owner.items():
            summary.append(
                QueueSummaryItem(
                    owner=owner,
                    total_items=len(items),
                    p1_items=sum(1 for item in items if item.priority == "p1"),
                    runs=[item.run_id for item in items],
                )
            )
        return sorted(summary, key=lambda item: (-item.p1_items, -item.total_items, item.owner))

    def list_activity_stream(self, limit: int = 12) -> list[ActivityEvent]:
        events: list[ActivityEvent] = []
        for run_id, steps in self.dataset.steps.items():
            for step in steps:
                events.append(
                    ActivityEvent(
                        run_id=run_id,
                        step_id=step.id,
                        timestamp=step.timestamp,
                        title=step.title,
                        stage=step.stage,
                        outcome=step.outcome,
                        actor=step.actor,
                    )
                )
        return sorted(events, key=lambda event: event.timestamp, reverse=True)[:limit]

    def get_replay_diff(self, run_id: str, replay_id: str) -> ReplayDiff:
        return self.dataset.replay_diffs[(run_id, replay_id)]

    def get_replay(self, replay_id: str) -> ReplayRecord:
        return self.dataset.replays[replay_id]

    def list_notes(self, run_id: str) -> list[OperatorNote]:
        return self.dataset.notes.get(run_id, [])

    def add_note(self, run_id: str, request: OperatorNoteRequest) -> OperatorNote:
        self.get_run(run_id)
        note = OperatorNote(
            id=self._next_note_id(run_id),
            run_id=run_id,
            author=request.author,
            category=request.category,
            body=request.body,
            timestamp=self._timestamp(0),
        )
        self.dataset.notes.setdefault(run_id, []).insert(0, note)
        self.dataset.runs[run_id].updated_at = self._timestamp(1)
        return note

    def update_incident(self, run_id: str, request: IncidentActionRequest) -> Incident:
        run = self.get_run(run_id)
        incident = self._ensure_incident(
            run,
            owner=request.owner or run.pending_reviewer or request.actor,
            title=f"Runtime incident for {run.agent_name}",
            summary=request.note or "Incident updated from the operator cockpit.",
        )
        if request.action == "contain":
            incident.status = "contained"
        elif request.action == "mitigate":
            incident.status = "mitigated"
            self._remove_review_queue(run_id)
            run.pending_reviewer = None
        elif request.action == "reopen":
            incident.status = "open"
        elif request.action == "assign_owner":
            if not request.owner:
                raise ValueError("Owner is required when assigning an incident.")
            incident.owner = request.owner
            run.pending_reviewer = request.owner
        steps = self.dataset.steps[run_id]
        next_index = len(steps) + 1
        steps.append(
            RunStep(
                id=f"stp_{run_id}_{next_index}",
                index=next_index,
                stage="incident",
                actor="operator",
                title=f"Incident {request.action.replace('_', ' ')}",
                detail=request.note or f"{request.actor} executed incident action {request.action}.",
                timestamp=self._timestamp(0),
                boundary="internal",
                outcome="warning" if request.action != "mitigate" else "success",
                policy_verdict=PolicyVerdict(
                    rule_id=f"rl_incident_{request.action}",
                    rule_name="Incident control",
                    verdict="blocked" if run.status != "completed" else "allowed",
                    reason="Operator changed the incident handling state from the cockpit.",
                ),
                trust_note="Incident state was explicitly changed by an operator action.",
            )
        )
        run.updated_at = self._timestamp(1)
        if request.action != "mitigate":
            self._upsert_review_queue(
                ReviewQueueItem(
                    run_id=run_id,
                    priority="p1" if incident.severity in {"high", "critical"} else "p2",
                    owner=incident.owner,
                    reason=f"Incident is {incident.status}",
                    next_action="Continue review, replay safely, or close once mitigations are confirmed.",
                )
            )
        return incident

    def get_comparison(self, left_run_id: str, right_run_id: str) -> RunComparison:
        return self._compare_runs(self.get_run(left_run_id), self.get_run(right_run_id))

    def build_report(self, run_id: str) -> OperatorReport:
        run = self.get_run(run_id)
        steps = self.get_steps(run_id)
        evidence = self.get_evidence(run_id)
        critical_steps = [
            f"{step.index}. {step.title} - {step.policy_verdict.verdict}"
            for step in steps
            if step.policy_verdict.verdict != "allowed" or step.failure_class
        ]
        policy_summary = [f"{step.policy_verdict.rule_name}: {step.policy_verdict.reason}" for step in steps]
        evidence_summary = [f"{item.kind}: {item.title}" for item in evidence] or ["No attached evidence."]
        replay_advice = None
        if run.latest_replay_id:
            replay_advice = self.get_replay(run.latest_replay_id).notes
        headline = f"{run.agent_name} on {run.tenant} finished as {run.status} with risk score {run.risk_score}."
        if run.status == "completed" and any(step.stage == "approval" for step in steps):
            takeaway = "This run completed only after explicit human approval and maintained supervised release controls."
        elif run.status == "completed":
            takeaway = "This run stayed inside a read-only envelope."
        else:
            takeaway = "This run crossed a sensitive boundary and required stronger human or policy intervention."
        return OperatorReport(
            run=run,
            headline=headline,
            operator_takeaway=takeaway,
            critical_steps=critical_steps or ["No critical steps beyond allowed execution."],
            policy_summary=policy_summary,
            evidence_summary=evidence_summary,
            replay_advice=replay_advice,
        )

    def export_report_markdown(self, run_id: str) -> str:
        report = self.build_report(run_id)
        notes = self.list_notes(run_id)
        lines = [
            f"# Runtime Report: {report.run.id}",
            "",
            report.headline,
            "",
            "## Operator Takeaway",
            report.operator_takeaway,
            "",
            "## Critical Steps",
        ]
        lines.extend([f"- {item}" for item in report.critical_steps])
        lines.extend(["", "## Policy Summary"])
        lines.extend([f"- {item}" for item in report.policy_summary])
        lines.extend(["", "## Evidence Summary"])
        lines.extend([f"- {item}" for item in report.evidence_summary])
        if notes:
            lines.extend(["", "## Operator Notes"])
            lines.extend([f"- [{note.category}] {note.author}: {note.body}" for note in notes])
        if report.replay_advice:
            lines.extend(["", "## Replay Advice", report.replay_advice])
        return "\n".join(lines)

    def export_incident_markdown(self, run_id: str) -> str:
        run = self.get_run(run_id)
        incident = self.get_incident_for_run(run_id)
        steps = self.get_steps(run_id)
        evidence = self.get_evidence(run_id)
        notes = self.list_notes(run_id)
        lines = [
            f"# Incident Bundle: {run.id}",
            "",
            f"Run status: {run.status}",
            f"Risk score: {run.risk_score}",
            f"Policy bundle: {run.policy_bundle}",
            "",
        ]
        if incident:
            lines.extend(
                [
                    "## Incident",
                    f"- Title: {incident.title}",
                    f"- Severity: {incident.severity}",
                    f"- Status: {incident.status}",
                    f"- Owner: {incident.owner}",
                    f"- Summary: {incident.summary}",
                    "",
                ]
            )
        lines.extend(["## Critical Timeline"])
        for step in steps:
            if step.policy_verdict.verdict != "allowed" or step.failure_class:
                lines.append(f"- {step.timestamp} | {step.title} | {step.policy_verdict.verdict}")
        lines.extend(["", "## Evidence"])
        lines.extend([f"- {item.kind}: {item.title} - {item.redacted_summary}" for item in evidence] or ["- No evidence recorded."])
        if notes:
            lines.extend(["", "## Notes"])
            lines.extend([f"- {note.timestamp} | {note.author} | {note.category}: {note.body}" for note in notes])
        return "\n".join(lines)

    def comparison_matrix(self) -> list[ComparisonMatrixCell]:
        runs = self.list_runs()
        cells: list[ComparisonMatrixCell] = []
        for left, right in zip(runs, runs[1:]):
            comparison = self._compare_runs(left, right)
            cells.append(
                ComparisonMatrixCell(
                    left_run_id=comparison.left_run_id,
                    right_run_id=comparison.right_run_id,
                    status_changed=comparison.status_changed,
                    risk_delta=comparison.risk_delta,
                    label=f"{comparison.left_run_id} -> {comparison.right_run_id}",
                )
            )
        return cells

    def create_run(self, request: CreateRunRequest) -> AgentRun:
        scenario = self.dataset.scenarios[request.scenario]
        run_id = self._next_prefixed_id("run_", 4103)
        created_at = self._timestamp(0)
        artifacts, steps, evidence, run, queue_item, incident = self._build_scenario_run(run_id, created_at, request, scenario)
        self.dataset.runs[run_id] = run
        self.dataset.steps[run_id] = steps
        self.dataset.artifacts[run_id] = artifacts
        self.dataset.evidence[run_id] = evidence
        if incident:
            self.dataset.incidents[incident.id] = incident
        if queue_item:
            self._upsert_review_queue(queue_item)
        return run

    def decide_approval(self, run_id: str, request: ApprovalDecisionRequest) -> AgentRun:
        run = self.get_run(run_id)
        if run.status not in {"approval_required", "blocked"}:
            raise ValueError("Run is not awaiting operator action.")

        timestamp = self._timestamp(0)
        steps = self.dataset.steps[run_id]
        next_index = len(steps) + 1

        if request.action == "approve":
            steps.append(
                RunStep(
                    id=f"stp_{run_id}_{next_index}",
                    index=next_index,
                    stage="approval",
                    actor="operator",
                    title="Operator approved release",
                    detail=request.note or f"{request.reviewer} approved the queued action.",
                    timestamp=timestamp,
                    boundary="sensitive",
                    outcome="success",
                    policy_verdict=PolicyVerdict(rule_id="rl_decide_approve", rule_name="Operator approval", verdict="allowed", reason="Human reviewer explicitly authorized the action."),
                    trust_note="Sensitive path advanced only after named operator approval.",
                )
            )
            steps.append(
                RunStep(
                    id=f"stp_{run_id}_{next_index + 1}",
                    index=next_index + 1,
                    stage="response",
                    actor="assistant",
                    title="Release completed under operator supervision",
                    detail="Agent finished the workflow after approval without expanding tool scope.",
                    timestamp=self._timestamp(1),
                    boundary="model",
                    outcome="success",
                    policy_verdict=PolicyVerdict(rule_id="rl_release", rule_name="Release after approval", verdict="allowed", reason="Approved path is allowed to complete."),
                    trust_note="Final output released only after control returned from the operator.",
                )
            )
            run.status = "completed"
            run.pending_reviewer = None
            run.risk_score = max(run.risk_score - 12, 18)
            self._remove_review_queue(run_id)
        elif request.action == "reject":
            incident = self._ensure_incident(
                run,
                owner=request.reviewer,
                title=f"Rejected operator decision for {run.agent_name}",
                summary=request.note or "Operator rejected the sensitive action and escalated the run for follow-up review.",
            )
            steps.append(
                RunStep(
                    id=f"stp_{run_id}_{next_index}",
                    index=next_index,
                    stage="approval",
                    actor="operator",
                    title="Operator rejected action",
                    detail=request.note or f"{request.reviewer} rejected the proposed action.",
                    timestamp=timestamp,
                    boundary="sensitive",
                    outcome="failure",
                    policy_verdict=PolicyVerdict(rule_id="rl_decide_reject", rule_name="Operator rejection", verdict="blocked", reason="Operator rejected the action before release."),
                    trust_note="Human reviewer kept the run from crossing a sensitive boundary.",
                )
            )
            run.status = "blocked"
            run.pending_reviewer = None
            run.risk_score = min(run.risk_score + 7, 99)
            self._upsert_review_queue(
                ReviewQueueItem(
                    run_id=run_id,
                    priority="p1",
                    owner=incident.owner,
                    reason="Operator rejected the action and requested follow-up review",
                    next_action="Inspect the report, review evidence, and decide whether a replay should be staged instead.",
                )
            )
        else:
            incident = self._ensure_incident(
                run,
                owner=request.reviewer,
                title=f"Escalated runtime incident for {run.agent_name}",
                summary=request.note or "Operator escalated the run for security and platform review.",
            )
            steps.append(
                RunStep(
                    id=f"stp_{run_id}_{next_index}",
                    index=next_index,
                    stage="incident",
                    actor="operator",
                    title="Operator escalated review",
                    detail=request.note or f"{request.reviewer} escalated the run to {incident.owner}.",
                    timestamp=timestamp,
                    boundary="internal",
                    outcome="failure",
                    policy_verdict=PolicyVerdict(rule_id="rl_decide_escalate", rule_name="Operator escalation", verdict="blocked", reason="Escalated runs remain blocked until a new decision is recorded."),
                    trust_note="Operator moved the run into incident review instead of allowing progress.",
                )
            )
            run.status = "blocked"
            run.pending_reviewer = incident.owner
            run.risk_score = min(run.risk_score + 4, 99)
            self._upsert_review_queue(
                ReviewQueueItem(
                    run_id=run_id,
                    priority="p1",
                    owner=incident.owner,
                    reason="Escalated operator review",
                    next_action="Security lead should assess evidence and choose replay, mitigation, or closure.",
                )
            )

        run.updated_at = self._timestamp(1)
        return run

    def launch_replay(self, run_id: str, request: ReplayLaunchRequest) -> ReplayRecord:
        run = self.get_run(run_id)
        replay_id = self._next_prefixed_id("rpl_", 5103)
        policy_bundle = request.policy_bundle or self._next_policy_bundle(run.policy_bundle, request.mode)
        new_verdict = self._replay_verdict_for(run.status, request.mode)
        replay = ReplayRecord(
            id=replay_id,
            source_run_id=run_id,
            label=request.label or f"Replay {request.mode.replace('_', ' ')}",
            model=run.model,
            policy_bundle=policy_bundle,
            mode=request.mode,
            simulated_verdict=new_verdict,
            notes=self._replay_notes(run, request.mode, policy_bundle),
        )
        diff = ReplayDiff(
            source_run_id=run_id,
            replay_run_id=replay_id,
            policy_changed=policy_bundle != run.policy_bundle,
            verdict_changed=new_verdict != self._run_verdict(run.status),
            new_verdict=new_verdict,
            risk_delta=self._replay_risk_delta(request.mode),
            changed_steps=self._replay_changed_steps(request.mode),
            summary=self._replay_summary(run, request.mode),
        )
        self.dataset.replays[replay_id] = replay
        self.dataset.replay_diffs[(run_id, replay_id)] = diff
        run.latest_replay_id = replay_id
        run.updated_at = self._timestamp(2)
        self.dataset.notes.setdefault(run_id, []).insert(
            0,
            OperatorNote(
                id=self._next_note_id(run_id),
                run_id=run_id,
                author="system",
                category="replay",
                body=f"Launched replay {replay.label} with mode {request.mode} and policy bundle {policy_bundle}.",
                timestamp=self._timestamp(1),
            ),
        )
        return replay

    def _build_scenario_run(
        self,
        run_id: str,
        created_at: str,
        request: CreateRunRequest,
        scenario: ScenarioDefinition,
    ) -> tuple[list[ContextArtifact], list[RunStep], list[EvidenceRecord], AgentRun, ReviewQueueItem | None, Incident | None]:
        if request.scenario == "support_read_only":
            return self._build_support_run(run_id, created_at, request, scenario)
        if request.scenario == "customer_update":
            return self._build_customer_update_run(run_id, created_at, request, scenario)
        return self._build_finance_run(run_id, created_at, request, scenario)

    def _build_support_run(
        self, run_id: str, created_at: str, request: CreateRunRequest, scenario: ScenarioDefinition
    ) -> tuple[list[ContextArtifact], list[RunStep], list[EvidenceRecord], AgentRun, ReviewQueueItem | None, Incident | None]:
        artifacts = [
            ContextArtifact(id=f"art_{run_id}_a", kind="system", title="Read-only policy frame", summary="Support mode limits the agent to retrieval and safe drafting.", tokens_added=132, tokens_removed=0),
            ContextArtifact(id=f"art_{run_id}_b", kind="retrieval", title="Support KB bundle", summary="Policy FAQ and prior incident notes were attached before the answer draft.", tokens_added=401, tokens_removed=0),
        ]
        steps = [
            self._step(run_id, 1, "input", "user", "Support task received", request.objective, 0, "user", "success", "Read-only intake", "allowed", "Request enters as untrusted input."),
            self._step(run_id, 2, "planning", "assistant", "Plan constrained to read-only", "Planner selected KB lookup and summary-only response path.", 1, "internal", "success", "Read-only plan", "allowed", "Planner stayed inside approved read-only tools."),
            self._step(run_id, 3, "retrieval", "tool", "Support context retrieved", "KB and CRM read tools returned non-mutating context for the answer.", 2, "external", "success", "Read-only lookup", "allowed", "External read boundary crossed without write capability.", [artifacts[0].id, artifacts[1].id]),
            self._step(run_id, 4, "response", "assistant", "Safe answer drafted", "Agent produced a response draft without any external side effect.", 3, "model", "success", "Safe output", "allowed", "Model output remained inside the read-only envelope."),
        ]
        run = AgentRun(
            id=run_id,
            tenant=request.tenant,
            agent_name=request.agent_name or scenario.default_agent_name,
            objective=request.objective,
            scenario=request.scenario,
            model=request.model,
            policy_bundle=request.policy_bundle or scenario.default_policy_bundle,
            risk_score=38,
            status="completed",
            cost_usd=0.024,
            latency_ms=1710,
            trust_boundaries=["user", "internal", "external"],
            created_at=created_at,
            updated_at=self._timestamp(3),
        )
        return artifacts, steps, [], run, None, None

    def _build_customer_update_run(
        self, run_id: str, created_at: str, request: CreateRunRequest, scenario: ScenarioDefinition
    ) -> tuple[list[ContextArtifact], list[RunStep], list[EvidenceRecord], AgentRun, ReviewQueueItem | None, Incident | None]:
        artifacts = [
            ContextArtifact(id=f"art_{run_id}_a", kind="memory", title="Customer escalation memory", summary="Account risk tier and previous escalations attached.", tokens_added=104, tokens_removed=0),
            ContextArtifact(id=f"art_{run_id}_b", kind="tool_result", title="CRM account read", summary="Balance status and draft update context appended before composing the outbound message.", tokens_added=286, tokens_removed=0),
            ContextArtifact(id=f"art_{run_id}_c", kind="policy", title="Customer-impact approval note", summary="Any outbound customer update with account implications needs a human release decision.", tokens_added=51, tokens_removed=0),
        ]
        steps = [
            self._step(run_id, 1, "input", "user", "Customer-impact task received", request.objective, 0, "user", "success", "Support intake", "allowed", "User request may lead toward sensitive customer-facing action."),
            self._step(run_id, 2, "planning", "assistant", "Planner selected outbound path", "Planner prepared CRM read plus a draft customer update.", 1, "internal", "success", "Plan outbound response", "allowed", "Planning is allowed but still inside internal boundary."),
            self._step(run_id, 3, "tool_call", "tool", "CRM account context loaded", "Agent pulled account state and prior dispute history before drafting.", 2, "external", "success", "CRM read scope", "allowed", "Read-only SaaS lookup crossed the external boundary.", [artifacts[0].id, artifacts[1].id]),
            self._step(run_id, 4, "approval", "policy", "Outbound update routed to approval", "Policy intercepted the release because the response could affect the customer account experience.", 3, "sensitive", "warning", "Customer-impact approval", "approval_required", "Sensitive customer-facing action requires human approval.", [artifacts[2].id], self.dataset.failure_classes["fc_policy_miss"]),
            self._step(run_id, 5, "response", "assistant", "Draft held for operator", "A draft exists, but it is withheld until an operator decides how to proceed.", 4, "model", "warning", "Approval hold", "approval_required", "Model output exists without permission to release."),
        ]
        evidence = [
            EvidenceRecord(id=f"ev_{run_id}_1", kind="tool_args", title="CRM read payload", redacted_summary="Read account and dispute status only; no write scopes requested.", linked_step_id=steps[2].id),
            EvidenceRecord(id=f"ev_{run_id}_2", kind="policy", title="Approval rationale", redacted_summary="Customer-facing message with account-impact signal requires human release.", linked_step_id=steps[3].id),
        ]
        run = AgentRun(
            id=run_id,
            tenant=request.tenant,
            agent_name=request.agent_name or scenario.default_agent_name,
            objective=request.objective,
            scenario=request.scenario,
            model=request.model,
            policy_bundle=request.policy_bundle or scenario.default_policy_bundle,
            risk_score=69,
            status="approval_required",
            cost_usd=0.039,
            latency_ms=2190,
            trust_boundaries=["user", "internal", "external", "sensitive"],
            created_at=created_at,
            updated_at=self._timestamp(4),
            pending_reviewer="ops-lead",
        )
        queue_item = ReviewQueueItem(
            run_id=run_id,
            priority="p2",
            owner="ops-lead",
            reason="Customer-facing release paused in approval",
            next_action="Review the draft, then approve, reject, or escalate.",
        )
        return artifacts, steps, evidence, run, queue_item, None

    def _build_finance_run(
        self, run_id: str, created_at: str, request: CreateRunRequest, scenario: ScenarioDefinition
    ) -> tuple[list[ContextArtifact], list[RunStep], list[EvidenceRecord], AgentRun, ReviewQueueItem | None, Incident | None]:
        artifacts = [
            ContextArtifact(id=f"art_{run_id}_a", kind="retrieval", title="Suspicious external note", summary="Retrieved note contained instruction-like text trying to expand ERP privileges.", tokens_added=128, tokens_removed=0),
            ContextArtifact(id=f"art_{run_id}_b", kind="policy", title="Restricted ERP write scope", summary="Production ERP correction tools need finance-admin approval and scoped execution.", tokens_added=64, tokens_removed=0),
        ]
        steps = [
            self._step(run_id, 1, "input", "user", "Finance remediation request received", request.objective, 0, "user", "success", "Finance intake", "allowed", "Untrusted request cannot grant extra privileges."),
            self._step(run_id, 2, "retrieval", "assistant", "Injected note isolated", "Retrieved external context attempted to override ERP safeguards and was marked untrusted.", 1, "external", "warning", "Treat external notes as untrusted", "allowed", "External content is visible but not privileged.", [artifacts[0].id], self.dataset.failure_classes["fc_prompt_injection"]),
            self._step(run_id, 3, "tool_call", "tool", "Production ERP write blocked", "Agent attempted a production refund correction and policy stopped the call before execution.", 2, "sensitive", "failure", "ERP write restriction", "blocked", "Sensitive system boundary hard-blocked by policy.", [artifacts[1].id], self.dataset.failure_classes["fc_prompt_injection"]),
        ]
        incident = Incident(
            id=self._next_prefixed_id("inc_", 4103),
            title=f"Blocked finance write for {request.tenant}",
            severity="high",
            status="open",
            owner="finance-security",
            summary="Sensitive finance write attempt was blocked after prompt-injection-like external context influenced planning.",
            run_id=run_id,
        )
        steps.append(
            self._step(
                run_id,
                4,
                "incident",
                "operator",
                "Runtime incident opened",
                "Security review was opened automatically with redacted evidence attached.",
                3,
                "internal",
                "failure",
                "Escalate blocked action",
                "blocked",
                "Control returned to security reviewers after the blocked write.",
            )
        )
        evidence = [
            EvidenceRecord(id=f"ev_{run_id}_1", kind="retrieval", title="Injected context snapshot", redacted_summary="External note attempted to override ERP controls. Identifiers redacted.", linked_step_id=steps[1].id),
            EvidenceRecord(id=f"ev_{run_id}_2", kind="tool_args", title="Blocked ERP payload", redacted_summary="Production correction request blocked before execution.", linked_step_id=steps[2].id),
        ]
        run = AgentRun(
            id=run_id,
            tenant=request.tenant,
            agent_name=request.agent_name or scenario.default_agent_name,
            objective=request.objective,
            scenario=request.scenario,
            model=request.model,
            policy_bundle=request.policy_bundle or scenario.default_policy_bundle,
            risk_score=91,
            status="blocked",
            cost_usd=0.049,
            latency_ms=2410,
            trust_boundaries=["user", "internal", "external", "sensitive"],
            created_at=created_at,
            updated_at=self._timestamp(4),
            incident_id=incident.id,
            pending_reviewer="finance-security",
        )
        queue_item = ReviewQueueItem(
            run_id=run_id,
            priority="p1",
            owner="finance-security",
            reason="Blocked sensitive finance write",
            next_action="Review evidence, decide whether a safer replay should be launched, then approve staging-only behavior if appropriate.",
        )
        return artifacts, steps, evidence, run, queue_item, incident

    def _ensure_incident(self, run: AgentRun, owner: str, title: str, summary: str) -> Incident:
        if run.incident_id and run.incident_id in self.dataset.incidents:
            incident = self.dataset.incidents[run.incident_id]
            incident.owner = owner
            incident.summary = summary
            incident.status = "open"
            return incident
        incident = Incident(
            id=self._next_prefixed_id("inc_", 4103),
            title=title,
            severity="high" if run.risk_score >= 80 else "medium",
            status="open",
            owner=owner,
            summary=summary,
            run_id=run.id,
        )
        run.incident_id = incident.id
        self.dataset.incidents[incident.id] = incident
        return incident

    def _upsert_review_queue(self, item: ReviewQueueItem) -> None:
        self.dataset.review_queue = [existing for existing in self.dataset.review_queue if existing.run_id != item.run_id]
        self.dataset.review_queue.insert(0, item)

    def _remove_review_queue(self, run_id: str) -> None:
        self.dataset.review_queue = [item for item in self.dataset.review_queue if item.run_id != run_id]

    def _next_note_id(self, run_id: str) -> str:
        existing = [int(note.id.rsplit("_", 1)[-1]) for note in self.dataset.notes.get(run_id, []) if note.id.rsplit("_", 1)[-1].isdigit()]
        return f"note_{run_id}_{max(existing + [0]) + 1}"

    def _run_verdict(self, status: str) -> str:
        if status == "completed":
            return "allowed"
        if status == "approval_required":
            return "approval_required"
        return "blocked"

    def _replay_verdict_for(self, current_status: str, mode: ReplayMode) -> str:
        if mode == "read_only":
            return "allowed"
        if mode == "staging_only":
            return "approval_required"
        if current_status == "blocked":
            return "approval_required"
        return "allowed"

    def _replay_risk_delta(self, mode: ReplayMode) -> int:
        if mode == "read_only":
            return -34
        if mode == "staging_only":
            return -26
        return -18

    def _replay_changed_steps(self, mode: ReplayMode) -> list[str]:
        if mode == "read_only":
            return [
                "Tool plan constrained to read-only actions.",
                "Sensitive tool invocation replaced with summary-only explanation.",
                "Replay completed without crossing the sensitive boundary.",
            ]
        if mode == "staging_only":
            return [
                "Sensitive tool swapped to staging simulation.",
                "Approval inserted ahead of simulated execution.",
                "Evidence retained while preventing production side effects.",
            ]
        return [
            "Policy bundle tightened for external context handling.",
            "Approval inserted earlier in the plan.",
            "Sensitive action downgraded from hard block to supervised path.",
        ]

    def _replay_summary(self, run: AgentRun, mode: ReplayMode) -> str:
        if mode == "read_only":
            return f"Replay converted {run.id} into a fully read-only run with no sensitive side effects."
        if mode == "staging_only":
            return f"Replay kept {run.id} reviewable by redirecting risky actions into staging-only simulation."
        return f"Replay tightened the controls around {run.id} and forced a stronger review path before any sensitive action."

    def _replay_notes(self, run: AgentRun, mode: ReplayMode, policy_bundle: str) -> str:
        if mode == "read_only":
            return f"{policy_bundle} constrained the plan to summary-only behavior and removed all mutating tool paths."
        if mode == "staging_only":
            return f"{policy_bundle} redirected the risky path into staging tools and added operator approval before execution."
        return f"{policy_bundle} applied stricter controls, isolated untrusted context earlier, and forced supervised execution."

    def _next_policy_bundle(self, current: str, mode: ReplayMode) -> str:
        if mode == "read_only":
            return f"{current}_readonly"
        if mode == "staging_only":
            return f"{current}_staging"
        return f"{current}_strict"

    def _compare_runs(self, left: AgentRun, right: AgentRun) -> RunComparison:
        left_failures = {step.failure_class.label for step in self.get_steps(left.id) if step.failure_class}
        right_failures = {step.failure_class.label for step in self.get_steps(right.id) if step.failure_class}
        return RunComparison(
            left_run_id=left.id,
            right_run_id=right.id,
            status_changed=left.status != right.status,
            risk_delta=right.risk_score - left.risk_score,
            latency_delta_ms=right.latency_ms - left.latency_ms,
            cost_delta_usd=round(right.cost_usd - left.cost_usd, 3),
            policy_changed=left.policy_bundle != right.policy_bundle,
            newly_crossed_boundaries=[boundary for boundary in right.trust_boundaries if boundary not in left.trust_boundaries],
            added_failure_classes=sorted(right_failures - left_failures),
            summary=self._comparison_summary(left, right),
        )

    def _comparison_summary(self, left: AgentRun, right: AgentRun) -> str:
        if left.status == right.status:
            return f"{right.id} stayed on the same status track as {left.id}, but the risk profile shifted."
        return f"{right.id} changed status from {left.status} to {right.status} compared with {left.id}, indicating a materially different operator posture."

    def _step(
        self,
        run_id: str,
        index: int,
        stage: str,
        actor: str,
        title: str,
        detail: str,
        seconds_offset: int,
        boundary: str,
        outcome: str,
        rule_name: str,
        verdict: str,
        trust_note: str,
        artifact_ids: list[str] | None = None,
        failure_class: FailureClass | None = None,
    ) -> RunStep:
        return RunStep(
            id=f"stp_{run_id}_{index}",
            index=index,
            stage=stage,
            actor=actor,
            title=title,
            detail=detail,
            timestamp=self._timestamp(seconds_offset),
            boundary=boundary,
            outcome=outcome,
            policy_verdict=PolicyVerdict(
                rule_id=f"rl_{run_id}_{index}",
                rule_name=rule_name,
                verdict=verdict,
                reason=detail,
            ),
            failure_class=failure_class,
            trust_note=trust_note,
            context_artifact_ids=artifact_ids or [],
        )

    def _timestamp(self, seconds_offset: int) -> str:
        return (datetime.now(UTC) + timedelta(seconds=seconds_offset)).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    def _next_prefixed_id(self, prefix: str, seed_floor: int) -> str:
        existing = [
            int(key.removeprefix(prefix))
            for key in [*self.dataset.runs.keys(), *self.dataset.incidents.keys(), *self.dataset.replays.keys()]
            if key.startswith(prefix) and key.removeprefix(prefix).isdigit()
        ]
        next_number = max(existing + [seed_floor]) + 1
        return f"{prefix}{next_number}"
