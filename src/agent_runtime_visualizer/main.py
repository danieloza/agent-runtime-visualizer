from __future__ import annotations

from importlib import resources

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

from .models import ApprovalDecisionRequest, CreateRunRequest, IncidentActionRequest, OperatorNoteRequest, ReplayLaunchRequest
from .services import RuntimeService


def create_app(service: RuntimeService | None = None) -> FastAPI:
    runtime_service = service or RuntimeService.seeded()
    app = FastAPI(title="Agent Runtime Visualizer", version="0.2.0")
    app.state.runtime_service = runtime_service

    def _service() -> RuntimeService:
        return app.state.runtime_service

    def _safe(getter):
        try:
            return getter()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Resource not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/health")
    def health() -> dict[str, object]:
        return _service().health()

    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard() -> str:
        return resources.files("agent_runtime_visualizer").joinpath("dashboard.html").read_text(encoding="utf-8")

    @app.get("/favicon.ico")
    def favicon() -> Response:
        return Response(status_code=204)

    @app.get("/overview")
    def overview():
        return _service().dashboard_payload()

    @app.get("/summary")
    def summary():
        return _service().summary()

    @app.get("/scenarios")
    def list_scenarios():
        return _service().list_scenarios()

    @app.get("/runs")
    def list_runs():
        return _service().list_runs()

    @app.post("/runs")
    def create_run(payload: CreateRunRequest):
        return _service().create_run(payload)

    @app.get("/runs/{run_id}")
    def get_run(run_id: str):
        return _safe(lambda: _service().get_run(run_id))

    @app.get("/runs/{run_id}/timeline")
    def get_timeline(run_id: str):
        return _safe(lambda: _service().get_steps(run_id))

    @app.get("/runs/{run_id}/artifacts")
    def get_artifacts(run_id: str):
        return _safe(lambda: _service().get_artifacts(run_id))

    @app.get("/runs/{run_id}/evidence")
    def get_evidence(run_id: str):
        return _safe(lambda: _service().get_evidence(run_id))

    @app.get("/runs/{run_id}/notes")
    def get_notes(run_id: str):
        return _safe(lambda: _service().list_notes(run_id))

    @app.post("/runs/{run_id}/notes")
    def add_note(run_id: str, payload: OperatorNoteRequest):
        return _safe(lambda: _service().add_note(run_id, payload))

    @app.get("/runs/{run_id}/incident")
    def get_incident(run_id: str):
        return _safe(lambda: _service().get_incident_for_run(run_id))

    @app.post("/runs/{run_id}/approval")
    def decide_approval(run_id: str, payload: ApprovalDecisionRequest):
        return _safe(lambda: _service().decide_approval(run_id, payload))

    @app.post("/runs/{run_id}/replays")
    def launch_replay(run_id: str, payload: ReplayLaunchRequest):
        return _safe(lambda: _service().launch_replay(run_id, payload))

    @app.post("/runs/{run_id}/incident")
    def update_incident(run_id: str, payload: IncidentActionRequest):
        return _safe(lambda: _service().update_incident(run_id, payload))

    @app.get("/incidents")
    def list_incidents():
        return _service().list_incidents()

    @app.get("/failure-classes")
    def list_failure_classes():
        return _service().list_failure_classes()

    @app.get("/review-queue")
    def review_queue():
        return _service().list_review_queue()

    @app.get("/queue-summary")
    def queue_summary():
        return _service().queue_summary()

    @app.get("/activity-stream")
    def activity_stream(limit: int = 12):
        return _service().list_activity_stream(limit)

    @app.get("/comparison-matrix")
    def comparison_matrix():
        return _service().comparison_matrix()

    @app.get("/runs/{run_id}/replays/{replay_id}")
    def get_replay(run_id: str, replay_id: str):
        replay = _safe(lambda: _service().get_replay(replay_id))
        if replay.source_run_id != run_id:
            raise HTTPException(status_code=404, detail="Replay not found for run")
        return replay

    @app.get("/runs/{run_id}/replays/{replay_id}/diff")
    def get_replay_diff(run_id: str, replay_id: str):
        return _safe(lambda: _service().get_replay_diff(run_id, replay_id))

    @app.get("/runs/{run_id}/compare/{other_run_id}")
    def get_run_compare(run_id: str, other_run_id: str):
        return _safe(lambda: _service().get_comparison(run_id, other_run_id))

    @app.get("/runs/{run_id}/report")
    def get_run_report(run_id: str):
        return _safe(lambda: _service().build_report(run_id))

    @app.get("/runs/{run_id}/report.md", response_class=PlainTextResponse)
    def get_run_report_markdown(run_id: str):
        return _safe(lambda: _service().export_report_markdown(run_id))

    @app.get("/runs/{run_id}/incident.md", response_class=PlainTextResponse)
    def get_incident_markdown(run_id: str):
        return _safe(lambda: _service().export_incident_markdown(run_id))

    return app


app = create_app()
