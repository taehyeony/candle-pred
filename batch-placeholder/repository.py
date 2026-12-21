"""PostgreSQL에서 Batch 실행 이력을 저장하고 갱신한다."""

import json
import os
from contextlib import contextmanager


class BatchRepository:
    """Batch 실행 이력의 PostgreSQL 저장소."""

    def __init__(self, connection_factory):
        """PostgreSQL 연결 생성 함수를 보관한다."""
        self._connection_factory = connection_factory

    @classmethod
    def from_environment(cls):
        """환경 변수로부터 Batch용 PostgreSQL 저장소를 구성한다."""
        host = os.environ.get("DB_HOST", "database")
        port = os.environ.get("DB_PORT", "5432")
        dbname = os.environ.get("DB_NAME", "candle_pred")
        user = os.environ.get("DB_USER", "candle_pred")
        password = os.environ.get("DB_PASSWORD")
        if not password:
            raise RuntimeError("DB_PASSWORD must be configured for Batch.")

        def connect():
            """설정된 접속 정보로 PostgreSQL 연결을 생성한다."""
            import psycopg2

            return psycopg2.connect(
                host=host,
                port=port,
                dbname=dbname,
                user=user,
                password=password,
                connect_timeout=10,
            )

        return cls(connect)

    @contextmanager
    def _connection(self):
        """트랜잭션을 처리하고 사용한 DB 연결을 닫는다."""
        connection = self._connection_factory()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def start_execution(self, module_name, started_at):
        """RUNNING 상태의 실행 이력을 만들고 식별자를 반환한다."""
        with self._connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                    INSERT INTO batch_executions (module_name, status, started_at)
                    VALUES (%s, 'RUNNING', %s)
                    RETURNING execution_id
                    """,
                (module_name, started_at),
            )
            return cursor.fetchone()[0]

    def finish_execution(
        self,
        execution_id,
        status,
        finished_at,
        result,
        error_message=None,
    ):
        """실행 종료 상태와 처리 요약을 DB 이력에 저장한다."""
        details = json.dumps(result.details, ensure_ascii=False)
        with self._connection() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                    UPDATE batch_executions
                    SET status = %s,
                        finished_at = %s,
                        collected_count = %s,
                        predicted_count = %s,
                        missing_count = %s,
                        error_message = %s,
                        details = %s::jsonb
                    WHERE execution_id = %s AND status = 'RUNNING'
                    """,
                (
                    status,
                    finished_at,
                    result.collected_count,
                    result.predicted_count,
                    result.missing_count,
                    error_message,
                    details,
                    execution_id,
                ),
            )
            if cursor.rowcount != 1:
                raise RuntimeError(f"Batch execution {execution_id} was not RUNNING.")
