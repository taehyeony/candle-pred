"""Batch Runner의 실행 흐름과 결과 알림을 검증한다."""

import unittest
from datetime import datetime, timezone

from cli import _run_daily_pipeline
from notifier import DiscordNotifier
from runner import BatchOutcome, BatchResult, BatchRunner, BatchSkipped


class FakeRepository:
    """실행 이력 저장 호출을 기록하는 테스트 대역."""

    def __init__(self):
        """테스트에서 실행 상태 저장 호출을 기록한다."""
        self.started = []
        self.finished = []

    def start_execution(self, module_name, started_at):
        """가짜 실행 식별자를 반환하고 시작 이력을 저장한다."""
        self.started.append((module_name, started_at))
        return len(self.started)

    def finish_execution(
        self,
        execution_id,
        status,
        finished_at,
        result,
        error_message=None,
    ):
        """완료된 실행 이력을 테스트 목록에 저장한다."""
        self.finished.append(
            (execution_id, status, finished_at, result, error_message)
        )


class FakeNotifier:
    """알림 이벤트를 수집하는 테스트 대역."""

    def __init__(self):
        """테스트에서 알림 이벤트를 수집할 목록을 준비한다."""
        self.events = []

    def notify(self, event):
        """전달된 알림 이벤트를 테스트 목록에 추가한다."""
        self.events.append(event)


class DailyPipelineTests(unittest.TestCase):
    """일일 파이프라인의 순차 실행을 검증한다."""

    def test_runs_crawler_before_predictor_and_aggregates_results(self):
        """Crawler와 Predictor가 순서대로 실행되고 결과가 합산되는지 확인한다."""
        crawler_result = BatchResult(collected_count=10, missing_count=1, retry_count=1)
        predictor_result = BatchResult(predicted_count=8, missing_count=2, retry_count=2)

        class FakeRunner:
            """호출 순서와 모듈별 결과를 제공하는 테스트 Runner."""

            calls = []

            def run(self, module_name, operation):
                """실행 순서를 기록하고 모듈별 가짜 결과를 반환한다."""
                self.calls.append(module_name)
                result = (
                    crawler_result
                    if module_name == "CRAWLER"
                    else predictor_result
                )
                return BatchOutcome(len(self.calls), "SUCCESS", result)

        runner = FakeRunner()

        result = _run_daily_pipeline(runner)

        self.assertEqual(runner.calls, ["CRAWLER", "PREDICTOR"])
        self.assertEqual(result.collected_count, 10)
        self.assertEqual(result.predicted_count, 8)
        self.assertEqual(result.missing_count, 3)
        self.assertEqual(result.retry_count, 3)

    def test_skipped_crawler_prevents_predictor_run(self):
        """Crawler가 스킵되면 Predictor를 실행하지 않는지 확인한다."""
        class FakeRunner:
            """Crawler 스킵 상황을 재현하는 테스트 Runner."""

            calls = []

            def run(self, module_name, operation):
                """Crawler 스킵 결과를 반환하고 호출 순서를 기록한다."""
                self.calls.append(module_name)
                return BatchOutcome(
                    1,
                    "SKIPPED",
                    BatchResult(details={"skip_reason": "market holiday"}),
                )

        runner = FakeRunner()

        with self.assertRaisesRegex(
            RuntimeError,
            "Crawler batch finished with status SKIPPED",
        ):
            _run_daily_pipeline(runner)

        self.assertEqual(runner.calls, ["CRAWLER"])


class BatchRunnerTests(unittest.TestCase):
    """Runner의 실행 상태 전이와 알림을 검증한다."""

    def setUp(self):
        """고정 시각과 가짜 의존성으로 Runner를 준비한다."""
        self.repository = FakeRepository()
        self.notifier = FakeNotifier()
        self.times = iter(
            (
                datetime(2026, 12, 17, 0, 0, tzinfo=timezone.utc),
                datetime(2026, 12, 17, 0, 1, tzinfo=timezone.utc),
            )
        )
        self.timers = iter((10.0, 12.5))
        self.runner = BatchRunner(
            self.repository,
            self.notifier,
            clock=lambda: next(self.times),
            timer=lambda: next(self.timers),
        )

    def test_records_success_and_notifies(self):
        """성공 결과가 기록되고 알림 이벤트가 생성되는지 확인한다."""
        result = BatchResult(collected_count=12, retry_count=1)

        outcome = self.runner.run("CRAWLER", lambda: result)

        self.assertEqual(outcome, BatchOutcome(1, "SUCCESS", result))
        self.assertEqual(self.repository.finished[0][1], "SUCCESS")
        self.assertEqual(self.notifier.events[0].duration_seconds, 2.5)

    def test_records_failure_and_reraises(self):
        """실패 상태를 기록한 후 원래 예외를 다시 발생시키는지 확인한다."""
        def fail():
            """테스트용 오류를 발생시킨다."""
            raise RuntimeError("source unavailable")

        with self.assertRaisesRegex(RuntimeError, "source unavailable"):
            self.runner.run("CRAWLER", fail)

        self.assertEqual(self.repository.finished[0][1], "FAILED")
        self.assertEqual(
            self.repository.finished[0][4],
            "source unavailable",
        )
        self.assertEqual(self.notifier.events[0].status, "FAILED")

    def test_records_skipped_without_failing(self):
        """스킵 상태와 사유를 기록하고 정상적으로 반환하는지 확인한다."""
        def skip():
            """테스트용 스킵 사유를 발생시킨다."""
            raise BatchSkipped("market holiday")

        outcome = self.runner.run(
            "DAILY",
            skip,
        )

        self.assertEqual(outcome.status, "SKIPPED")
        self.assertEqual(self.repository.finished[0][1], "SKIPPED")
        self.assertIsNone(self.notifier.events[0].error_message)
        self.assertEqual(
            self.notifier.events[0].result.details["skip_reason"],
            "market holiday",
        )

    def test_discord_message_includes_retry_count(self):
        """Discord 메시지에 재시도 횟수와 수집 건수가 포함되는지 확인한다."""
        event = self.notifier.events
        self.runner.run(
            "CRAWLER",
            lambda: BatchResult(collected_count=5, retry_count=2),
        )
        message = DiscordNotifier.format_message(event[0])

        self.assertIn("Retries: 2", message)
        self.assertIn("Collected: 5", message)


if __name__ == "__main__":
    unittest.main()
