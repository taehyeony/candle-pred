"""Batch 명령행 인터페이스와 일일 배치 실행 순서를 정의한다."""

import argparse
import logging
import sys

from notifier import DiscordNotifier
from repository import BatchRepository
from runner import BatchResult, BatchRunner

logger = logging.getLogger("batch")


def _unimplemented_pipeline(module_name):
    """아직 구현되지 않은 파이프라인 실행을 명확한 오류로 종료한다."""
    raise NotImplementedError(f"{module_name} pipeline is not implemented yet.")


def _run_daily_pipeline(runner):
    """Crawler와 Predictor를 순서대로 실행하고 결과를 합산한다."""
    # 크롤러를 실행한다.
    crawler = runner.run(
        "CRAWLER",
        lambda: _unimplemented_pipeline("Crawler"),
    )
    # Crawler 실행이 실패하면 Predictor를 실행하지 않고 오류를 발생시킨다.
    if crawler.status != "SUCCESS":
        raise RuntimeError(f"Crawler batch finished with status {crawler.status}.")

    predictor = runner.run(
        "PREDICTOR",
        lambda: _unimplemented_pipeline("Predictor"),
    )
    if predictor.status != "SUCCESS":
        raise RuntimeError(f"Predictor batch finished with status {predictor.status}.")

    crawler_result = crawler.result
    predictor_result = predictor.result
    return BatchResult(
        collected_count=crawler_result.collected_count,
        predicted_count=predictor_result.predicted_count,
        missing_count=(
            crawler_result.missing_count + predictor_result.missing_count
            if (
                crawler_result.missing_count is not None
                and predictor_result.missing_count is not None
            )
            else None
        ),
        retry_count=crawler_result.retry_count + predictor_result.retry_count,
        details={
            "crawler_execution_id": crawler.execution_id,
            "predictor_execution_id": predictor.execution_id,
        },
    )


def main(argv=None):
    """CLI 명령을 파싱하고 공통 Batch Runner로 실행한다."""
    parser = argparse.ArgumentParser(
        description="공통 Batch 실행 및 상태 기록 프레임워크"
    )
    parser.add_argument("command", choices=("crawler", "predictor", "daily"))
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)sZ %(levelname)s %(name)s: %(message)s",
    )
    try:
        runner = BatchRunner(
            repository=BatchRepository.from_environment(),
            notifier=DiscordNotifier.from_environment(),
        )
        if args.command == "daily":
            runner.run("DAILY", lambda: _run_daily_pipeline(runner))
        else:
            module_name = args.command.upper()
            runner.run(
                module_name,
                lambda: _unimplemented_pipeline(module_name.title()),
            )
    except Exception:
        logger.exception("Batch command '%s' failed.", args.command)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
