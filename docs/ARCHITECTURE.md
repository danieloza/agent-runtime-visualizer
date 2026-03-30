# Architecture

Agent Runtime Visualizer is split into three simple layers:

- `repository.py`
  holds seeded runtime data for runs, steps, artifacts, evidence, incidents, and replay diffs
- `services.py`
  exposes read-oriented application logic and summary payloads
- `main.py`
  provides the FastAPI surface and serves the operator dashboard

The dashboard uses the API instead of hardcoded inline objects so the UI reflects the same structured runtime model as the backend.

Additional review surfaces:

- `/summary` exposes cross-run operator metrics such as boundary exposure and highest-risk run
- `/runs/{run_id}/compare/{other_run_id}` exposes directional run deltas
- `/runs/{run_id}/report` exposes operator-facing narrative summaries for escalation and handoff
- `/review-queue` exposes attention-worthy runs with next-action metadata
- `/comparison-matrix` exposes compact cross-run drift signals for scanning the fleet
- `/runs/{run_id}/report.md` exposes a markdown export surface for handoff notes or ticket attachments
