import httpx

from app.services import RunOutcome, trigger_run
from energy_document_pipeline.cli import BuildReportResult, PipelineRunResult


def _fake_report() -> BuildReportResult:
    return BuildReportResult(
        field_outcomes=[],
        agreements=[],
        review_items=[],
        regex_results={},
        llm_results={},
        llm_model="llama3.1:8b",
        llm_host="http://localhost:11434",
    )


def test_trigger_run_returns_success_outcome() -> None:
    def fake_runner(tolerance_pct: float) -> PipelineRunResult:
        return PipelineRunResult(run_id="abc123", report=_fake_report())

    outcome = trigger_run(runner=fake_runner)

    assert outcome == RunOutcome(success=True, run_id="abc123", error_message=None)


def test_trigger_run_catches_network_error() -> None:
    def failing_runner(tolerance_pct: float) -> PipelineRunResult:
        raise httpx.ConnectError("connection refused")

    outcome = trigger_run(runner=failing_runner)

    assert outcome.success is False
    assert outcome.run_id is None
    assert "connection refused" in outcome.error_message
