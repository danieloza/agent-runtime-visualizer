# Agent Runtime Visualizer

> Operator-facing console for AI agents with live scenario launches, approval decisions, trust boundaries, incidents, and replay diffs.

> [!NOTE]
> **Archived** early prototype (March 2026), continued in [agent-control-plane](https://github.com/danieloza/agent-control-plane), then [AGIP](https://github.com/danieloza/agentic-governance-intelligence-platform). See the [lineage](https://github.com/danieloza/agentic-governance-intelligence-platform#lineage).

## Why this project exists

Most agent demos show that a tool call happened. Operators need to know much more:

- what happened in each stage of a run
- which policy rule allowed, flagged, or blocked the action
- where trust boundaries were crossed
- which artifacts changed the model context
- what evidence supports an incident
- what would happen if the same run replayed under stricter controls

Agent Runtime Visualizer models that review layer.

## What it includes

- runtime timeline across user input, planning, retrieval, tool calls, approvals, and incidents
- policy overlay with per-step verdicts and rationales
- trust boundary tagging for user, internal, external, and sensitive systems
- context artifact diffs that show what entered the run
- evidence records and incident summaries for risky runs
- scenario launcher for creating new runs directly from the cockpit
- operator actions for approve, reject, and escalate decisions
- incident controls for contain, mitigate, reopen, and owner reassignment
- replay launcher for stricter policy, staging-only, or read-only reruns
- replay diff view that compares original behavior against a safer simulated rerun
- global activity stream for latest runtime events across all runs
- operator notes for handoff, risk, approval, incident, and replay context
- queue ownership summary for workload distribution across reviewers
- incident bundle export for audit-friendly handoff
- run-to-run comparison for risk, latency, cost, boundaries, and failure-class drift
- operator report export with critical steps, policy summary, and replay advice
- taxonomy and boundary exposure overview for multi-run review
- review queue for attention-worthy runs with priority and next action
- lightweight comparison matrix for scanning directional run changes
- browser dashboard for operator-style walkthroughs

## API

- `GET /health`
- `GET /dashboard`
- `GET /overview`
- `GET /summary`
- `GET /scenarios`
- `GET /runs`
- `POST /runs`
- `GET /runs/{run_id}`
- `GET /runs/{run_id}/timeline`
- `GET /runs/{run_id}/artifacts`
- `GET /runs/{run_id}/evidence`
- `GET /runs/{run_id}/incident`
- `POST /runs/{run_id}/approval`
- `POST /runs/{run_id}/replays`
- `GET /runs/{run_id}/report`
- `GET /runs/{run_id}/compare/{other_run_id}`
- `GET /incidents`
- `GET /failure-classes`
- `GET /review-queue`
- `GET /queue-summary`
- `GET /activity-stream`
- `GET /comparison-matrix`
- `GET /runs/{run_id}/replays/{replay_id}`
- `GET /runs/{run_id}/replays/{replay_id}/diff`
- `GET /runs/{run_id}/notes`
- `GET /runs/{run_id}/report.md`
- `POST /runs/{run_id}/incident`
- `POST /runs/{run_id}/notes`
- `GET /runs/{run_id}/incident.md`

## Quickstart

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .
pip install pytest httpx
uvicorn agent_runtime_visualizer.main:app --reload
```

Open:

- `http://127.0.0.1:8000/dashboard`
- `http://127.0.0.1:8000/runs`

## How To Use It

1. Open `/dashboard`.
2. Start a run from `Launch Scenario`.
3. Use `Support read-only` for a clean successful path.
4. Use `Customer update approval` to get a run that stops in approval.
5. Use `Blocked finance write` to trigger a hard block, incident, and replay path.
6. Select a run from the left rail.
7. Use `Approve`, `Reject`, or `Escalate` to mutate the run in the operator cockpit.
8. Use the incident controls to contain, mitigate, reopen, or reassign incident ownership.
9. Use `Replay under stricter policy` or pick another replay mode to generate a new replay diff and safer alternative path.
10. Add operator notes for handoff and risk context directly from the cockpit.
11. Watch `Activity Stream` and `Queue Ownership` to see the newest runtime events and reviewer workload.
12. Open `/runs/{run_id}/report.md` or `/runs/{run_id}/incident.md` for exportable handoff bundles.

## Seeded Runtime Stories

- `run_4101` clean read-only support run
- `run_4102` customer-impact workflow routed to approval
- `run_4103` blocked finance ERP write after prompt injection signal and incident escalation

## Proof Assets

- [Dashboard walkthrough](docs/assets/screen-01-dashboard.png)
- [Live approval action](docs/assets/screen-02-live-approval.png)
- [Operator console state](docs/assets/screen-03-operator-console.png)
- [LinkedIn post draft](docs/LINKEDIN_POST.md)

## What This Project Proves

- AI runtime visualization can be grounded in structured traces, not decorative chat bubbles
- policy and trust-boundary reasoning can be surfaced step-by-step for operators
- replay compare can explain how stricter controls change outcomes
- incident evidence and context artifacts belong in the same operator console
- operator reports and comparison deltas make the system useful for review, not just demos
- review queue and matrix views make it look like a real operator workstation instead of a single-run explorer
