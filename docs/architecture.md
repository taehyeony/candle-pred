# Candle-Pred MVP 시스템 아키텍처

> 기준일: 2026-12-07
>
> 이 문서는 Candle-Pred의 시스템 수준 구조와 공통 원칙을 설명합니다.
> 구현 상세, 데이터 스키마, 운영 절차는 문서 말미의 참조 문서에서 확인합니다.

## 목차

1. [시스템 개요 및 핵심 목표](#1-시스템-개요-및-핵심-목표)
2. [시스템 구조 및 모듈 책임](#2-시스템-구조-및-모듈-책임)
3. [데이터 흐름](#3-데이터-흐름)
4. [기술 의사결정](#4-기술-의사결정)
5. [참조 문서](#5-참조-문서)

---

## 1. 시스템 개요 및 핵심 목표

Candle-Pred는 KOSPI, KOSDAQ, KONEX 상장 한국 주식을 단기·중기·장기 관점으로 예측하는 MVP 시스템입니다.

환율, 원자재, 거시경제 지표와 해외 주식 시장 지수를 예측 피처로 수집합니다. 예측 대상은 국내 주식으로 제한하며 해외 주식은 예측 대상으로 포함하지 않습니다. 기사 수집과 기사 기반 피처는 MVP 범위에서 제외하며 후속 단계로 추가합니다.

### 핵심 목표

- KOSPI, KOSDAQ, KONEX 상장 시계열과 정형 예측 피처를 일일 배치로 수집하고 재실행 가능하게 적재합니다.
- 자체 학습한 다중 Horizon 예측 모델을 사용해 단기(1~3거래일), 중기(1개월), 장기(3개월) 예측을 일일 배치로 생성합니다.
- 예측은 내부 배치에서 생성하며 외부 HTTP API로 노출하지 않습니다.
- 사용자 조회는 인증된 Backend API를 통해서만 제공합니다.
- 배치 실행 실패와 재시도 결과는 로그 및 Discord로 운영자가 즉시 확인할 수 있도록 합니다.

### MVP 범위

필수 기능:

1. 종목 마스터 조회
2. 일봉 시계열 조회와 일·주·월·년 차트 제공
3. 과거 데이터의 부드러운 탐색과 구간별 지연 로드
4. 1~3거래일, 1개월, 3개월 Horizon 예측 조회
5. 예측 범위의 중심 추정치, 하한, 상한과 신뢰도 표시
6. 일일 배치 상태와 최근 수집·예측 실행 상태 조회 - 관리자
7. 모델 버전, 학습 기간, 피처 스냅샷 버전과 예측 메타데이터 조회
8. 전일 종가 보존과 이동평균 등 최소 기준선과 예측 모델의 단순 비교
9. Horizon별 검증 요약과 방향 정확도, 등락률 RMSE 조회
10. 예측 범위와 불확실성의 사용자 안내
11. 누락 데이터, 최근 수집 시각 등 데이터 품질 상태 표시
12. 사용자별 관심종목 등록, 조회와 관리

기사 수집과 분석 기능은 후속 단계에서 별도로 추가합니다.

- 예측 대상: KOSPI, KOSDAQ, KONEX
- 예측 기간:
  - 단기: 1거래일 후, 2거래일 후, 3거래일 후
  - 중기: 기준일로부터 약 1개월 후의 거래일
  - 장기: 기준일로부터 약 3개월 후의 거래일
- 예측 출력: 신뢰도와 함께 제공되는 종가 등락률 범위

## 2. 시스템 구조 및 모듈 책임

```mermaid
flowchart TB
    Internet[사용자 브라우저]
    subgraph Host[단일 호스트]
        DailyCron[호스트 cron 매일 21:00 KST]
        HostScript[호스트 운영 스크립트: 일일 락]

        subgraph Docker[Docker Compose]
            subgraph BatchContainer[Batch 컨테이너]
                BatchImage[공통 Python Batch 이미지]
                DailyPipeline[일일 파이프라인]
                CrawlerModule[Crawler 실행 모듈]
                PredictorModule[Predictor 실행 모듈]
                NotifierModule[공통 알림 모듈]
                BatchImage --> CrawlerModule
                BatchImage --> PredictorModule
                BatchImage --> NotifierModule
                BatchImage --> DailyPipeline
                DailyPipeline --> CrawlerModule --> PredictorModule
            end

            Backend[Spring Backend 컨테이너]
            Frontend[Next.js Frontend 컨테이너]
            Nginx[Nginx Reverse Proxy]
            DB[(PostgreSQL 컨테이너)]
        end

        DailyCron --> HostScript
        HostScript -->|docker compose run --rm batch daily| BatchContainer
        Nginx -->|화면 요청| Frontend
        Nginx -->|API 요청 /api| Backend
        ModelArtifacts[(호스트 모델 아티팩트 디렉터리)]
        BatchContainer <-->|읽기/쓰기 바인드 마운트| ModelArtifacts
    end

    Internet -->|HTTPS| Nginx
    Sources[KRX / pykrx calendar / FRED / yfinance]
    Sources --> CrawlerModule

    CrawlerModule -->|시세와 피처 UPSERT| DB
    DB --> PredictorModule
    PredictorModule -->|예측과 메타데이터 저장| DB
    DB --> Backend

    CrawlerModule --> NotifierModule
    PredictorModule --> NotifierModule
    NotifierModule --> Discord[Discord 외부 웹훅]
```

- **Batch Runner**: 호스트 cron이 매일 운영 스크립트를 통해 공통 Python Batch 이미지의 `daily` 엔트리포인트를 실행합니다. `daily`가 거래일을 확인하고, 거래일이면 Crawler와 Predictor를 순차 실행하며 주말 또는 휴장일이면 `SKIPPED`로 기록합니다. 개별 엔트리포인트는 수동 실행과 검증에 사용할 수 있습니다.
- **Crawler 모듈**: 한국 주식 시계열과 정형 피처를 수집하고 재실행 가능한 UPSERT 적재를 수행합니다.
- **Predictor 모듈**: PostgreSQL에 저장된 피처 스냅샷을 조회해 다중 Horizon 예측을 생성하고 결과를 저장합니다.
- **Model Registry**: 공통 모델의 버전, 학습 기간, 피처 스키마 버전, 검증 지표와 외부 모델 아티팩트 위치 및 체크섬을 PostgreSQL에 관리합니다.

### MVP 컨테이너 구성

MVP 애플리케이션은 다음 6개 서비스로 구성합니다. 이 중 4개는 상시 실행하고 `batch`는 일일 작업 때 일회성 컨테이너로 실행합니다. `flyway`는 데이터베이스 마이그레이션을 서비스입니다.

1. `database`: 시계열, 피처 스냅샷, 예측, 사용자와 관심종목 저장
2. `backend`: Spring Boot 조회 API와 인증 처리
3. `frontend`: Next.js 사용자 화면
4. `batch`: Crawler 또는 Predictor 모듈 실행
5. `nginx`: 외부 요청의 단일 진입점이며 Frontend와 Backend로 요청을 프록시
6. `flyway`: 시작 시 SQL 마이그레이션을 적용하고 종료하는 데이터베이스 관리용 서비스

### 컨테이너 네트워크와 실행 경계

- 외부에 공개하는 포트는 `nginx`에만 할당합니다. `frontend`, `backend`, `batch`, `database`는 호스트 포트에 직접 노출하지 않습니다.
- Frontend 화면 요청과 Backend API 요청은 Nginx를 통해 라우팅합니다. Backend는 Docker 네트워크 내에서만 통신하며, 클라이언트는 Nginx 프록시를 통해서만 Backend API에 접근합니다.
- 호스트 cron은 매일 한국 시간 21:00에 운영 스크립트를 호출합니다. 스크립트는 일일 파이프라인 전체에 대한 호스트 파일 락을 획득하고 `docker compose run --rm batch daily`를 실행합니다. Batch의 `daily` 엔트리포인트가 pykrx로 거래일을 확인하고, 거래일이면 Crawler 완료 후 Predictor를 실행하며 주말 또는 휴장일이면 두 작업을 건너뛰고 배치 상태를 `SKIPPED`로 기록합니다.
- 시스템 내부 표준 시각과 저장 시각은 UTC로 통일하고, 호스트 cron은 KST 21:00에 일일 파이프라인을 시작하도록 시간대를 명시적으로 설정합니다.

## 3. 데이터 흐름

1. 호스트 Linux cron이 한국 시간 21:00에 운영 스크립트를 실행합니다. 운영 스크립트는 일일 파이프라인 락을 획득한 뒤 `docker compose run --rm batch daily`를 실행합니다.
2. Batch의 `daily` 엔트리포인트가 pykrx로 거래일을 확인합니다. 주말 또는 휴장일이면 Crawler와 Predictor를 실행하지 않고 배치 상태를 `SKIPPED`로 기록합니다.
3. 거래일이면 Crawler 모듈이 한국 주식 시계열과 환율, 원자재, 거시경제 지표 및 해외 주식 시장 지수를 수집합니다.
4. 종목 마스터와 시세는 기본키 기준 UPSERT로 적재하며 정형 피처도 피처 스냅샷 테이블에 복합키와 버전 기준으로 멱등하게 갱신합니다.
5. Crawler 실행이 끝나면 Predictor 모듈이 PostgreSQL의 커밋된 피처 스냅샷만 읽어 예측 입력으로 사용합니다.
6. Local 다중 Horizon 모델이 1~3거래일, 1개월 및 3개월 시점의 등락률과 변동폭을 예측합니다.
7. 예측 범위는 중심 추정치, 명목 커버리지 80%에 해당하는 하한과 상한을 함께 저장합니다.
8. 예측 결과는 예측 기간, 모델 버전, 피처 스냅샷 버전, 기준일, 입력 데이터 완전성 및 누락·지연 사유와 함께 저장합니다.
9. 전일 종가 보존과 이동평균 기준선도 같은 검증 구조에서 계산하고 예측 비교 지표를 저장합니다.
10. Backend는 인증된 사용자 요청에 따라 시계열, 예측, 검증 요약, 배치 상태, 데이터 품질과 관심종목을 조회하여 Frontend에 제공합니다.

### 배치 및 예측 운영 규칙

- Crawler가 일부 외부 소스 수집에 실패하거나 데이터가 지연된 경우에도 Crawler 작업을 완료·기록한 뒤 사용 가능한 피처로 Predictor를 계속 실행합니다. DB 접속 불가 등 파이프라인을 진행할 수 없는 치명적 오류에서는 Predictor를 실행하지 않고 배치를 실패 처리합니다.
- 핵심 피처에 결측이 있으면 보간하지 않고 해당 종목의 예측을 건너뜁니다. 예측값은 제공하지 않으며 조회 응답과 화면에는 신뢰도 `N/A` 및 제외 사유를 표시합니다. 핵심 피처 목록은 피처 스키마 정의 시 명시합니다.
- 핵심 피처 이외의 외부 시장·거시경제 지표는 결측 발생 후 최대 3거래일까지 forward-fill합니다. 3거래일을 초과하면 추가 forward-fill하지 않고 지연 상태를 표시하며 신뢰도 등급을 낮춥니다. 해당 입력 상태와 사용한 값의 기준일을 예측 메타데이터에 기록합니다.
- 신규 상장 종목은 상장 후 60거래일의 관측 데이터가 쌓인 뒤 예측 대상에 포함합니다. 거래정지 종목은 정지 상태가 확인되는 즉시 예측 대상에서 제외하고 사유를 기록합니다.
- 피처 스냅샷은 기준일, 피처 스키마 버전과 종목 또는 시장 식별자를 기준으로 저장하며 멱등하게 갱신합니다.
- 배치 실행 상태는 최소 `RUNNING`, `SUCCESS`, `FAILED`, `SKIPPED`로 관리합니다.
- 호스트 운영 스크립트의 단일 파일 락이 일일 파이프라인 전체(Crawler와 Predictor)의 중복 실행을 차단합니다.
- 중기와 장기 목표일은 기준일에 자연일로 약 1개월 또는 3개월을 더한 뒤 휴일인 경우 가장 가까운 다음 거래일로 조정하는 규칙을 적용합니다.
- 신뢰도 등급은 예측이 맞을 확률로 해석하지 않습니다. 예측 구간의 정밀도, 과거 검증 안정성, 입력 데이터 완전성을 종합해 `High`/`Medium`/`Low` 3단계로 산출하고 명목 커버리지 80% 예측 구간 및 조건부 설명을 함께 제공합니다. 핵심 피처 결측으로 예측을 건너뛴 경우 등급은 `N/A`입니다. 등급별 구체적인 임계값은 모델 검증 설계에서 고정합니다.

## 4. 기술 의사결정

| 영역         | 핵심 선택                               | 선택 이유와 트레이드오프                                                                                                                                                                                                           |
| ------------ | --------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 수집         | Python 3.12, pandas, psycopg2, pykrx 등 | 정형 시계열과 거시·환율·원자재 피처를 일일 배치로 처리하고, pykrx로 한국 시장 거래일을 확인하며 재실행과 UPSERT를 지원합니다.                                                                                                      |
| 기사 분석    | MVP 제외, 후속 단계                     | 기사 수집과 LLM 분석은 초기 기능 범위에서 제외하며 스키마와 비용 통제는 기능 추가 시 별도로 결정합니다.                                                                                                                            |
| FastAPI      | MVP 제외                                | 예측은 내부 배치로 실행하며 외부 예측 API를 제공하지 않습니다. 실시간 추론이나 예측 실행 API가 필요해질 때 별도 도입합니다.                                                                                                        |
| 예측         | Local 다중 Horizon 예측 모델            | 정형 피처와 공통 구조로 1~3거래일, 1개월 및 3개월 예측을 생성합니다. 상세 전략은 별도 문서를 따릅니다.                                                                                                                             |
| 기준선       | 전일 종가 보존과 이동평균               | 예측 결과를 최소 기준선과 비교해 모델 개선 여부를 검증합니다.                                                                                                                                                                      |
| 신뢰구간     | Quantile 회귀 또는 Conformal Prediction | 명목 커버리지 80%의 예측 구간을 교정하고, 구간 정밀도·과거 검증 안정성·입력 데이터 완전성을 종합해 High/Medium/Low 등급을 제공합니다. 이는 예측이 맞을 확률을 뜻하지 않습니다.                                                     |
| 모델 검증    | Purged 시계열 워크포워드 검증           | 각 Horizon과 시장의 누수와 겹침을 제거해 등락률 RMSE와 방향 정확도를 평가합니다.                                                                                                                                                   |
| 모델 확장    | MVP 공통 베이스 모델, 검증 후 분리      | 검증과 재현 기준을 통과한 시장만 별도 모델을 배포합니다.                                                                                                                                                                           |
| 조회 API     | Java 21, Spring Boot                    | 인증, 검증, 트랜잭션과 관심종목 및 조회 API의 타입 안정적인 구조에 유리합니다.                                                                                                                                                     |
| 데이터베이스 | PostgreSQL                              | UPSERT, 시계열 조회, 트랜잭션과 배치 실행 상태 관리에 적합합니다.                                                                                                                                                                  |
| 프론트엔드   | Next.js + React                         | 일·주·월·년 차트, 예측 범위와 관심종목 화면을 제공하며 Backend REST 요청은 Nginx 프록시를 통해 전달합니다.                                                                                                                         |
| 배포         | Docker Compose                          | 단일 서버 MVP의 재현성과 운영 복잡도 사이의 균형을 제공합니다.                                                                                                                                                                     |
| 스케줄링     | 매일 실행하는 호스트 Linux cron 21:00   | 호스트 운영 스크립트가 일일 파이프라인 전체의 락을 획득하고 Batch의 `daily` 엔트리포인트를 실행합니다. 엔트리포인트가 pykrx로 거래일을 확인하고, 휴장일에는 `SKIPPED`로 기록하며 거래일에는 Crawler와 Predictor를 순차 실행합니다. |
| 알림         | Discord 웹훅                            | MVP 운영에 빠르게 도입할 수 있지만 대량 알림 집계를 제한합니다.                                                                                                                                                                    |
| 캐시/큐      | 초기 제외                               | Redis, Celery, Kafka와 RabbitMQ는 실제 병목과 다중 작업 요구가 확인된 뒤 도입합니다.                                                                                                                                               |
| 스키마 변경  | Flyway                                  | 언어와 무관하게 SQL 마이그레이션 이력과 적용 순서를 관리합니다. Python Crawler 및 학습 코드는 Flyway가 관리하는 PostgreSQL 스키마를 사용합니다.                                                                                    |

### 기술 결정 보완

- 피처 스냅샷 테이블은 예측 실행 시점의 모델 입력을 재현 가능한 스키마와 버전으로 저장하며, 완전성 및 데이터 신선도 메타데이터도 보존합니다.
- 예측 실행 시 원천 시계열을 직접 조회하는 방식은 사용하지 않습니다.
- 모델 바이너리는 DB에 저장하지 않고 호스트 디렉터리를 Batch 컨테이너에 바인드 마운트한 공유 볼륨에 보관합니다. Model Registry에는 아티팩트 경로와 무결성 확인용 체크섬을 저장합니다.
- Model Registry 메타데이터는 PostgreSQL 내부 테이블로 관리하며, 스키마 변경은 Flyway 마이그레이션으로 적용합니다.
- 한국 시장 거래일 및 휴장일은 Batch 이미지에 포함된 pykrx로 확인합니다. 휴장일에는 일일 파이프라인 엔트리포인트가 Crawler와 Predictor를 건너뛰고 `SKIPPED`로 기록합니다.

## 공식 용어

- **Crawler**: 원천 시계열과 정형 피처를 수집해 적재하는 모듈
- **Predictor**: 피처 스냅샷을 읽어 Horizon별 예측과 메타데이터를 저장하는 모듈
- **Batch Runner**: 호스트 cron과 Docker Compose에서 공통 Python Batch 이미지의 Crawler 또는 Predictor 엔트리포인트를 실행합니다.
- **Model Registry**: PostgreSQL에 저장되는 모델 버전, 학습 기간, 피처 스키마 버전과 검증 지표 메타데이터

## 5. 참조 문서

### 시스템 및 구현 상세

- [구현 단계별 타임라인](timeline.md)
