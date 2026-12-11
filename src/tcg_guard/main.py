"""Punkt wejscia aplikacji FastAPI (Warstwa 1: Ingestion & HTTP API)."""

from __future__ import annotations

from fastapi import FastAPI

app = FastAPI(
    title="TCG Guard API",
    description="OpenRouter LLM pipeline with deterministic Pokemon TCG business guardrails.",
    version="0.1.0",
)


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Prosty endpoint kontrolny."""
    return {"status": "ok"}


# TODO(Etap 5): Dodac POST /api/v1/analyze (message + opcjonalny UploadFile PDF/CSV)
# TODO(Etap 5): Dodac GET /api/v1/submissions/{submission_id}
