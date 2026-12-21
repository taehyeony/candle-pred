# Candle-Pred

Candle-Pred는 한국 주식시장 데이터를 수집하고 예측을 생성해 웹 애플리케이션으로 제공하는 MVP 프로젝트입니다.

> 현재 frontend, backend, batch 서비스는 임시 placeholder를 사용합니다. 아래 Batch 명령은 컨테이너 실행만 확인하며, 실제 데이터를 수집하거나 예측을 생성하지 않습니다.

## 사전 준비

- Docker 및 Docker Compose v2

## 서비스 실행

저장소 루트 디렉터리에서 아래 명령을 실행합니다.

```bash
cp .env.example .env
```

`.env` 파일을 열어 예시 `POSTGRES_PASSWORD` 값을 안전한 로컬 비밀번호로 변경합니다. `.env` 파일은 커밋하지 마세요.

```bash
docker compose config
docker compose up --build -d
docker compose ps
```

PostgreSQL 스키마는 `database/migrations`의 Flyway 마이그레이션으로 생성됩니다.

Compose는 상시 실행 서비스 4개(`database`, `backend`, `frontend`, `nginx`)를 시작합니다. `batch` 서비스는 필요할 때 한 번씩 실행하도록 구성되어 있습니다. 호스트에 포트를 공개하는 서비스는 Nginx뿐이며, 기본 주소는 <http://localhost:8080>입니다.

Nginx와 backend의 상태 확인 주소:

```bash
curl http://localhost:8080/healthz
curl http://localhost:8080/api/health
```

`.env`에서 `NGINX_PORT` 값을 변경했다면 `8080` 대신 변경한 포트를 사용하세요.

## Batch 명령 실행

```bash
docker compose run --rm batch crawler
docker compose run --rm batch predictor
docker compose run --rm batch daily
```

Batch Runner는 실행 상태와 결과를 `batch_executions`에 기록합니다. Discord 알림은
`.env`에 `DISCORD_WEBHOOK_URL`을 설정한 경우에만 전송됩니다. 현재 Crawler와 Predictor
파이프라인은 아직 구현되지 않았으므로 해당 명령은 실패 상태를 기록하고 종료됩니다.

## 자주 사용하는 명령

```bash
docker compose logs -f nginx
docker compose logs -f backend
docker compose down
```

`docker compose down`은 PostgreSQL 데이터 볼륨을 유지합니다. 데이터베이스 데이터를 삭제하려는 경우가 아니라면 `docker compose down -v`는 사용하지 마세요.

## 프로젝트 문서

- [시스템 아키텍처](docs/architecture.md)
- [구현 타임라인](docs/timeline.md)
