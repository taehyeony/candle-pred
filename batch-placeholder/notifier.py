"""Batch 실행 결과를 Discord 웹훅 메시지로 전달한다."""

import json
import logging
import os
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

logger = logging.getLogger("batch.notifier")


class DiscordNotifier:
    """Batch 이벤트를 선택적으로 Discord 웹훅에 전송한다."""

    def __init__(self, webhook_url=None):
        """Discord 웹훅 주소를 검증하고 알림 전송기를 초기화한다.

        Args:
            webhook_url: 사용할 Discord 웹훅 URL. 생략하면 알림을 보내지 않는다.

        Raises:
            ValueError: URL이 지원하는 Discord 웹훅 형식이 아닌 경우.
        """
        self._webhook_url = webhook_url
        if webhook_url:
            parsed_url = urlparse(webhook_url)
            if (
                parsed_url.scheme != "https"
                or parsed_url.hostname not in ("discord.com", "discordapp.com")
                or not parsed_url.path.startswith("/api/webhooks/")
            ):
                raise ValueError(
                    "DISCORD_WEBHOOK_URL is not a valid Discord webhook URL."
                )

    @classmethod
    def from_environment(cls):
        """환경 변수에서 웹훅 주소를 읽어 알림 전송기를 만든다.

        Returns:
            환경 변수 설정에 맞게 초기화한 알림 전송기.
        """
        webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
        if not webhook_url:
            logger.info(
                "DISCORD_WEBHOOK_URL is not set; Discord notifications are disabled."
            )
            return cls()
        return cls(webhook_url)

    @staticmethod
    def format_message(event):
        """Batch 완료 이벤트를 Discord 메시지 문자열로 변환한다.

        Args:
            event: 메시지로 변환할 배치 완료 이벤트.

        Returns:
            Discord 전송 제한에 맞춰 최대 1,900자로 자른 메시지.
        """
        result = event.result
        lines = [
            f"[Batch {event.status}] {event.module_name}",
            f"Started (UTC): {event.started_at.isoformat()}",
            f"Finished (UTC): {event.finished_at.isoformat()}",
            f"Duration: {event.duration_seconds:.2f}s",
            f"Retries: {result.retry_count}",
        ]
        if result.collected_count is not None:
            lines.append(f"Collected: {result.collected_count}")
        if result.predicted_count is not None:
            lines.append(f"Predicted: {result.predicted_count}")
        if result.missing_count is not None:
            lines.append(f"Missing: {result.missing_count}")
        if event.status == "SKIPPED":
            lines.append(f"Reason: {result.details['skip_reason']}")
        elif event.error_message:
            lines.append(f"Error: {event.error_message}")
        return "\n".join(lines)[:1900]

    def notify(self, event):
        """실행 결과를 설정된 Discord 웹훅으로 전송한다.

        Args:
            event: 전송할 배치 완료 이벤트.

        Note:
            전송 오류는 호출자에게 전파하지 않고 로그에 기록한다.
        """
        if not self._webhook_url:
            return

        payload = {
            "content": self.format_message(event),
            "allowed_mentions": {"parse": []},
        }
        request = Request(
            self._webhook_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=10) as response:
                if not 200 <= response.status < 300:
                    raise RuntimeError(
                        f"Discord returned unexpected HTTP status {response.status}."
                    )
        except (URLError, TimeoutError, RuntimeError):
            logger.exception(
                "Discord notification failed for %s execution %s.",
                event.module_name,
                event.execution_id,
            )
