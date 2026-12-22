"""PostgreSQL에서 Batch 실행 이력을 저장하고 갱신한다."""

import json
import os
from contextlib import contextmanager


class BatchRepository:
    """Batch 실행 이력의 PostgreSQL 저장소."""

    def __init__(self, connection_factory):
        """PostgreSQL 연결 생성 함수를 저장소에 연결한다.

        Args:
            connection_factory: 새 DB 연결을 반환하는 호출 가능 객체.
        """
        self._connection_factory = connection_factory

    @classmethod
    def from_environment(cls):
        """환경 변수로 Batch용 PostgreSQL 저장소를 구성한다.

        Returns:
            환경 변수에 설정된 접속 정보를 사용하는 저장소.

        Raises:
            RuntimeError: 필수 DB 비밀번호가 설정되지 않은 경우.
        """
        host = os.environ.get("DB_HOST", "database")
        port = os.environ.get("DB_PORT", "5432")
        dbname = os.environ.get("DB_NAME", "candle_pred")
        user = os.environ.get("DB_USER", "candle_pred")
        password = os.environ.get("DB_PASSWORD")
        if not password:
            raise RuntimeError("DB_PASSWORD must be configured for Batch.")

        def connect():
            """설정된 접속 정보로 PostgreSQL 연결을 생성한다.

            Returns:
                새 PostgreSQL 연결.
            """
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
        """트랜잭션 범위를 열고 사용이 끝난 DB 연결을 닫는다.

        Yields:
            활성 PostgreSQL 연결.
        """
        connection = self._connection_factory()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def start_execution(self, module_name, started_at):
        """실행 이력을 RUNNING 상태로 저장하고 식별자를 반환한다.

        Args:
            module_name: 실행할 배치 모듈 이름.
            started_at: 실행 시작 시각.

        Returns:
            데이터베이스가 생성한 실행 식별자.
        """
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
        """실행 종료 상태와 처리 요약을 DB 이력에 저장한다.

        Args:
            execution_id: 갱신할 실행 식별자.
            status: 최종 실행 상태.
            finished_at: 실행 종료 시각.
            result: 처리 건수와 부가 정보를 담은 결과.
            error_message: 실패 시 저장할 오류 메시지.

        Raises:
            RuntimeError: 해당 실행이 RUNNING 상태로 존재하지 않는 경우.
        """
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
