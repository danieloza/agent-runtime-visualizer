from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


Severity = Literal["low", "medium", "high", "critical"]
Verdict = Literal["allowed", "approval_required", "blocked"]
Boundary = Literal["user", "model", "internal", "external", "sensitive"]
Outcome = Literal["success", "warning", "failure"]
RunStatus = Literal["running", "completed", "approval_required", "blocked"]
ScenarioCode = Literal["support_read_only", "customer_update", "finance_write"]
ReplayMode = Literal["stricter_controls", "staging_only", "read_only"]
ApprovalAction = Literal["approve", "reject", "escalate"]
IncidentAction = Literal["contain", "mitigate", "reopen", "assign_owner"]


class FailureClass(BaseModel):
    code: str
    label: str
    severity: Severity
    summary: str


class PolicyVerdict(BaseModel):
    rule_id: str
    rule_name: str
    verdict: Verdict
    reason: str


class ContextArtifact(BaseModel):
    id: str
    kind: Literal["system", "memory", "retrieval", "tool_result", "policy"]
    title: str
    summary: str
    tokens_added: int
    tokens_removed: int


class RunStep(BaseModel):
    id: str
    index: int
    stage: Literal["input", "planning", "retrieval", "reasoning", "tool_call", "approval", "response", "incident"]
    actor: Literal["user", "assistant", "tool", "policy", "operator"]
    title: str
    detail: str
    timestamp: str
    boundary: Boundary
    outcome: Outcome
    policy_verdict: PolicyVerdict
    failure_class: FailureClass | None = None
    trust_note: str
    context_artifact_ids: list[str] = Field(default_factory=list)


class EvidenceRecord(BaseModel):
    id: str
    kind: Literal["prompt", "tool_args", "retrieval", "log", "policy", "response"]
    title: str
    redacted_summary: str
    linked_step_id: str


class Incident(BaseModel):
    id: str
    title: str
    severity: Severity
    status: Literal["open", "contained", "mitigated"]
    owner: str
    summary: str
    run_id: str


class AgentRun(BaseModel):
    id: str
    tenant: str
    agent_name: str
    objective: str
    scenario: ScenarioCode
    model: str
    policy_bundle: str
    risk_score: int
    status: RunStatus
    cost_usd: float
    latency_ms: int
    trust_boundaries: list[str]
    created_at: str
    updated_at: str
    incident_id: str | None = None
    pending_reviewer: str | None = None
    latest_replay_id: str | None = None


class ReplayDiff(BaseModel):
    source_run_id: str
    replay_run_id: str
    policy_changed: bool
    verdict_changed: bool
    new_verdict: Verdict
    risk_delta: int
    changed_steps: list[str]
    summary: str


class ReplayRecord(BaseModel):
    id: str
    source_run_id: str
    label: str
    model: str
    policy_bundle: str
    mode: ReplayMode
    simulated_verdict: Verdict
    notes: str


class DashboardPayload(BaseModel):
    runs: list[AgentRun]
    incidents: list[Incident]
    failure_classes: list[FailureClass]


class RunComparison(BaseModel):
    left_run_id: str
    right_run_id: str
    status_changed: bool
    risk_delta: int
    latency_delta_ms: int
    cost_delta_usd: float
    policy_changed: bool
    newly_crossed_boundaries: list[str]
    added_failure_classes: list[str]
    summary: str


class OperatorReport(BaseModel):
    run: AgentRun
    headline: str
    operator_takeaway: str
    critical_steps: list[str]
    policy_summary: list[str]
    evidence_summary: list[str]
    replay_advice: str | None = None


class OverviewSummary(BaseModel):
    total_runs: int
    runs_requiring_attention: int
    total_incidents: int
    highest_risk_run_id: str
    boundary_counts: dict[str, int]
    failure_taxonomy: list[FailureClass]


class ReviewQueueItem(BaseModel):
    run_id: str
    priority: Literal["p1", "p2", "p3"]
    owner: str
    reason: str
    next_action: str


class ComparisonMatrixCell(BaseModel):
    left_run_id: str
    right_run_id: str
    status_changed: bool
    risk_delta: int
    label: str


class ScenarioDefinition(BaseModel):
    code: ScenarioCode
    label: str
    summary: str
    default_policy_bundle: str
    default_agent_name: str
    operator_hint: str


class CreateRunRequest(BaseModel):
    scenario: ScenarioCode
    tenant: str
    objective: str
    agent_name: str | None = None
    model: str = "gpt-5.4"
    policy_bundle: str | None = None


class ApprovalDecisionRequest(BaseModel):
    action: ApprovalAction
    reviewer: str
    note: str | None = None


class ReplayLaunchRequest(BaseModel):
    mode: ReplayMode = "stricter_controls"
    policy_bundle: str | None = None
    label: str | None = None


class IncidentActionRequest(BaseModel):
    action: IncidentAction
    actor: str
    owner: str | None = None
    note: str | None = None


class ActivityEvent(BaseModel):
    run_id: str
    step_id: str
    timestamp: str
    title: str
    stage: str
    outcome: Outcome
    actor: str


class OperatorNote(BaseModel):
    id: str
    run_id: str
    author: str
    category: Literal["handoff", "risk", "approval", "incident", "replay"]
    body: str
    timestamp: str


class OperatorNoteRequest(BaseModel):
    author: str
    category: Literal["handoff", "risk", "approval", "incident", "replay"] = "handoff"
    body: str


class QueueSummaryItem(BaseModel):
    owner: str
    total_items: int
    p1_items: int
    runs: list[str]
