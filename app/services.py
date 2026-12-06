from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import httpx

from energy_document_pipeline.cli import PipelineRunResult, execute_pipeline_run


@dataclass
class RunOutcome:
    success: bool
    run_id: str | None
    error_message: str | None


def trigger_run(
    tolerance_pct: float = 1.0,
    runner: Callable[[float], PipelineRunResult] = execute_pipeline_run,
) -> RunOutcome:
    try:
        result = runner(tolerance_pct)
    except httpx.HTTPError as exc:
        return RunOutcome(success=False, run_id=None, error_message=str(exc))
    return RunOutcome(success=True, run_id=result.run_id, error_message=None)
