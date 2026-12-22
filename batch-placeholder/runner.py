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

    Attributes:
        collected_count (int | None): 실제 수집된 데이터 건수.
        predicted_count (int | None): 예측/추론이 완료된 데이터 건수.
        missing_count (int | None): 누락되거나 처리되지 않은 데이터 건수.
        retry_count (int): 재시도 횟수(기본값 0).
        details (dict): 작업별 부가 메타데이터 및 오류 정보.
    """

    collected_count: int | None = None
    predicted_count: int | None = None
    missing_count: int | None = None
    retry_count: int = 0
    details: dict = field(default_factory=dict)


@dataclass(frozen=True)
class BatchEvent:
    """저장과 알림에 사용하는 배치 완료 이벤트를 나타낸다.

    Attributes:
        execution_id (int): 배치 실행 식별자.
        module_name (str): 배치 모듈 이름.
        status (str): 배치 실행 상태("SUCCESS", "FAILED", "SKIPPED").
        started_at (datetime): 배치 시작 시각.
        finished_at (datetime): 배치 종료 시각.
        duration_seconds (float): 배치 실행 소요 시간(초).
        result (BatchResult): 배치 처리 결과.
        error_message (str | None): 배치 실패 시 오류 메시지.
    """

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
    """Runner가 반환하는 실행 식별자, 상태, 처리 결과를 담는다.

    Attributes:
        execution_id (int): 배치 실행 식별자.
        status (str): 실행 결과 상태("SUCCESS", "FAILED", "SKIPPED").
        result (BatchResult): 배치 작업이 반환한 처리 결과.
    """

    execution_id: int
    status: str
    result: BatchResult


class BatchSkipped(Exception):
    """배치를 FAILED가 아닌 SKIPPED 상태로 기록하도록 나타내는 예외."""


class BatchRunner:
    """개별 배치 작업의 상태 관리와 공통 후처리를 수행한다."""

    def __init__(self, repository, notifier, clock=None, timer=monotonic):
        """Runner가 사용할 저장소, 알림기 및 시간 측정 함수를 설정한다.

        Args:
            repository: 실행 시작 및 종료 이력을 저장하는 객체.
            notifier: 실행 완료 이벤트를 전달하는 객체.
            clock: UTC 시각을 반환하는 함수. 생략하면 현재 UTC 시각을 사용한다.
            timer: 경과 시간을 측정하는 단조 증가 시계 함수.
        """
        self._repository = repository
        self._notifier = notifier
        self._clock = clock or (lambda: datetime.now(UTC))
        self._timer = timer

    def run(self, module_name, operation):
        """작업을 실행하고 성공·실패·스킵 상태를 기록한다.

        Args:
            module_name: 실행할 배치 모듈 이름.
            operation: `BatchResult`를 반환하는 작업 함수.

        Returns:
            실행 식별자, 최종 상태, 작업 결과를 담은 실행 결과.

        Raises:
            ValueError: 지원하지 않는 모듈 이름인 경우.
            TypeError: 작업이 `BatchResult`가 아닌 값을 반환한 경우.
            Exception: 작업에 실패한 경우. 상태를 기록한 뒤 원래 예외를 다시 발생시킨다.
        """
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
        """최종 상태와 실행 정보를 저장하고 완료 알림을 보낸다.

        Args:
            execution_id: 완료 처리할 실행 식별자.
            module_name: 배치 모듈 이름.
            status: 최종 실행 상태.
            started_at: 실행 시작 시각.
            started_timer: 실행 시작 시점의 단조 시계 값.
            result: 배치 처리 결과.
            error_message: 실패 시 기록할 오류 메시지.

        Returns:
            실행 식별자, 상태, 결과를 담은 `BatchOutcome`.
        """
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
        """알림을 보내고 전송 오류를 로그에 기록한다.

        Args:
            event: 전달할 배치 완료 이벤트.

        Note:
            알림 전송 실패는 배치 실행 결과에 영향을 주지 않는다.
        """
        try:
            self._notifier.notify(event)
        except Exception:
            logger.exception(
                "Notification delivery raised an error for %s execution %s.",
                event.module_name,
                event.execution_id,
            )
