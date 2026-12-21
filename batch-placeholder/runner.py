"""공통 Batch 실행 상태와 결과 기록을 관리한다."""

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import monotonic

logger = logging.getLogger("batch.runner")
VALID_MODULES = frozenset(("DAILY", "CRAWLER", "PREDICTOR"))


@dataclass(frozen=True)
class BatchResult:
    """배치 처리 건수와 재시도 및 부가 결과를 담는다.

    건수가 None이면 해당 작업에서 그 지표를 제공하지 않았다는 뜻이다.
    """

    collected_count: int | None = None
    predicted_count: int | None = None
    missing_count: int | None = None
    retry_count: int = 0
    details: dict = field(default_factory=dict)


@dataclass(frozen=True)
class BatchEvent:
    """저장과 알림에 사용하는 배치 완료 이벤트를 나타낸다."""

    execution_id: int
    module_name: str
    status: str
    started_at: datetime
    finished_at: datetime
    duration_seconds: float
    result: BatchResult
    error_message: str | None = None


@dataclass(frozen=True)
class BatchOutcome:
    """Runner가 반환하는 실행 식별자, 상태, 처리 결과를 담는다."""

    execution_id: int
    status: str
    result: BatchResult


class BatchSkipped(Exception):
    """배치를 FAILED가 아닌 SKIPPED 상태로 기록하도록 나타내는 예외."""


class BatchRunner:
    """개별 배치 작업의 상태 관리와 공통 후처리를 수행한다."""

    def __init__(self, repository, notifier, clock=None, timer=monotonic):
        """실행 이력 저장소와 알림 전송기 등 Runner 의존성을 설정한다."""
        self._repository = repository
        self._notifier = notifier
        self._clock = clock or (lambda: datetime.now(UTC))
        self._timer = timer

    def run(self, module_name, operation):
        """작업을 실행하고 성공·실패·스킵 상태를 기록한다."""
        if module_name not in VALID_MODULES:
            raise ValueError(f"Unsupported batch module: {module_name}")

        started_at = self._clock()
        started_timer = self._timer()
        execution_id = self._repository.start_execution(module_name, started_at)

        try:
            result = operation()
            if not isinstance(result, BatchResult):
                raise TypeError("Batch operations must return a BatchResult.")
        except BatchSkipped as error:
            result = BatchResult(details={"skip_reason": str(error)})
            return self._finish(
                execution_id,
                module_name,
                "SKIPPED",
                started_at,
                started_timer,
                result,
            )
        except Exception as error:
            result = BatchResult(details={"error_type": type(error).__name__})
            self._finish(
                execution_id,
                module_name,
                "FAILED",
                started_at,
                started_timer,
                result,
                str(error)[:2000],
            )
            raise

        return self._finish(
            execution_id,
            module_name,
            "SUCCESS",
            started_at,
            started_timer,
            result,
        )

    def _finish(
        self,
        execution_id,
        module_name,
        status,
        started_at,
        started_timer,
        result,
        error_message=None,
    ):
        """최종 상태를 저장하고 실행 결과 알림을 보낸다."""
        finished_at = self._clock()
        duration_seconds = max(0.0, self._timer() - started_timer)
        self._repository.finish_execution(
            execution_id,
            status,
            finished_at,
            result,
            error_message,
        )
        event = BatchEvent(
            execution_id=execution_id,
            module_name=module_name,
            status=status,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=duration_seconds,
            result=result,
            error_message=error_message,
        )
        logger.info(
            "Batch %s execution %s finished with status %s in %.2fs.",
            module_name,
            execution_id,
            status,
            duration_seconds,
        )
        self._notify(event)
        return BatchOutcome(execution_id, status, result)

    def _notify(self, event):
        """알림 실패가 Batch 실행 결과를 덮지 않도록 오류를 기록한다."""
        try:
            self._notifier.notify(event)
        except Exception:
            logger.exception(
                "Notification delivery raised an error for %s execution %s.",
                event.module_name,
                event.execution_id,
            )
