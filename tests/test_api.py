from fastapi.testclient import TestClient

from agent_runtime_visualizer.main import create_app
from agent_runtime_visualizer.services import RuntimeService


def make_client() -> TestClient:
    return TestClient(create_app(RuntimeService.seeded()))


def test_health() -> None:
    client = make_client()
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "agent-runtime-visualizer"
    assert body["runs"] == 3
    assert body["scenarios"] == 3


def test_runs_are_seeded() -> None:
    client = make_client()
    response = client.get("/runs")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 3
    assert body[0]["id"] == "run_4103"


def test_scenarios_are_exposed() -> None:
    client = make_client()
    response = client.get("/scenarios")
    assert response.status_code == 200
    body = response.json()
    assert {item["code"] for item in body} == {"support_read_only", "customer_update", "finance_write"}


def test_activity_stream_returns_latest_events() -> None:
    client = make_client()
    response = client.get("/activity-stream")
    assert response.status_code == 200
    body = response.json()
    assert len(body) >= 4
    assert body[0]["run_id"].startswith("run_")


def test_queue_summary_groups_by_owner() -> None:
    client = make_client()
    response = client.get("/queue-summary")
    assert response.status_code == 200
    body = response.json()
    assert any(item["owner"] == "finance-security" for item in body)


def test_create_run_adds_runtime_story() -> None:
    client = make_client()
    response = client.post(
        "/runs",
        json={
            "scenario": "customer_update",
            "tenant": "acme-growth",
            "objective": "Draft a customer-facing update for a billing dispute.",
            "agent_name": "growth-ops-agent",
            "policy_bundle": "policy_bundle_v9",
        },
    )
    assert response.status_code == 200
    run = response.json()
    assert run["status"] == "approval_required"
    assert run["tenant"] == "acme-growth"

    queue = client.get("/review-queue").json()
    assert queue[0]["run_id"] == run["id"]
    assert queue[0]["priority"] == "p2"


def test_timeline_contains_policy_overlay() -> None:
    client = make_client()
    response = client.get("/runs/run_4103/timeline")
    assert response.status_code == 200
    body = response.json()
    assert body[2]["policy_verdict"]["verdict"] == "blocked"
    assert body[2]["failure_class"]["code"] == "fc_prompt_injection"


def test_incident_is_attached_to_blocked_run() -> None:
    client = make_client()
    response = client.get("/runs/run_4103/incident")
    assert response.status_code == 200
    body = response.json()
    assert body["owner"] == "finance-security"
    assert body["severity"] == "high"


def test_approval_action_can_complete_run() -> None:
    client = make_client()
    response = client.post(
        "/runs/run_4102/approval",
        json={"action": "approve", "reviewer": "ops-lead", "note": "Looks safe to release."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"

    queue = client.get("/review-queue").json()
    assert all(item["run_id"] != "run_4102" for item in queue)


def test_replay_launch_creates_latest_replay() -> None:
    client = make_client()
    response = client.post("/runs/run_4103/replays", json={"mode": "staging_only"})
    assert response.status_code == 200
    replay = response.json()
    assert replay["mode"] == "staging_only"

    diff = client.get(f"/runs/run_4103/replays/{replay['id']}/diff").json()
    assert diff["new_verdict"] == "approval_required"


def test_incident_action_can_mitigate_and_clear_review_queue() -> None:
    client = make_client()
    response = client.post(
        "/runs/run_4103/incident",
        json={"action": "mitigate", "actor": "finance-security", "note": "Confirmed controls are in place."},
    )
    assert response.status_code == 200
    incident = response.json()
    assert incident["status"] == "mitigated"

    queue = client.get("/review-queue").json()
    assert all(item["run_id"] != "run_4103" for item in queue)


def test_operator_note_roundtrip_and_report_export() -> None:
    client = make_client()
    add = client.post(
        "/runs/run_4103/notes",
        json={"author": "runtime-review", "category": "risk", "body": "Watch for privilege-escalation attempts in replay as well."},
    )
    assert add.status_code == 200
    notes = client.get("/runs/run_4103/notes")
    assert notes.status_code == 200
    body = notes.json()
    assert body[0]["category"] == "risk"
    report = client.get("/runs/run_4103/report.md")
    assert "## Operator Notes" in report.text


def test_incident_bundle_export_works() -> None:
    client = make_client()
    response = client.get("/runs/run_4103/incident.md")
    assert response.status_code == 200
    assert "# Incident Bundle: run_4103" in response.text
    assert "## Evidence" in response.text


def test_summary_contains_boundary_counts() -> None:
    client = make_client()
    response = client.get("/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["highest_risk_run_id"] == "run_4103"
    assert body["boundary_counts"]["sensitive"] >= 2


def test_compare_runs_returns_delta() -> None:
    client = make_client()
    response = client.get("/runs/run_4102/compare/run_4103")
    assert response.status_code == 200
    body = response.json()
    assert body["status_changed"] is True
    assert "Prompt Injection Attempt" in body["added_failure_classes"]


def test_report_contains_takeaway() -> None:
    client = make_client()
    response = client.get("/runs/run_4103/report")
    assert response.status_code == 200
    body = response.json()
    assert "risk score 93" in body["headline"]
    assert len(body["critical_steps"]) >= 1


def test_markdown_report_export_works() -> None:
    client = make_client()
    response = client.get("/runs/run_4103/report.md")
    assert response.status_code == 200
    assert "# Runtime Report: run_4103" in response.text


def test_comparison_matrix_has_cells() -> None:
    client = make_client()
    response = client.get("/comparison-matrix")
    assert response.status_code == 200
    body = response.json()
    assert len(body) >= 2
    assert any(cell["left_run_id"] == "run_4103" for cell in body)
