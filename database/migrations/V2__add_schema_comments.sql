COMMENT ON TABLE stocks IS
'국내 상장 종목의 식별자, 시장 구분, 상장 및 거래 상태를 관리하는 종목 마스터.';
COMMENT ON COLUMN stocks.standard_code IS
'거래소 표준 종목 코드이며 시세와 예측에서 종목을 연결하는 기본 식별자.';
COMMENT ON COLUMN stocks.short_code IS
'종목 검색과 외부 데이터 소스 조회에 사용하는 단축 종목 코드.';
COMMENT ON COLUMN stocks.market_type IS
'시장 구분. 허용값은 KOSPI, KOSDAQ, KONEX.';
COMMENT ON COLUMN stocks.trading_status IS
'현재 거래 상태. NORMAL, SUSPENDED, DELISTED 중 하나.';

COMMENT ON TABLE daily_prices IS
'종목별 일봉 시세와 거래 지표. 종목 및 거래일 기본키로 일자별 재수집을 멱등하게 처리한다.';
COMMENT ON COLUMN daily_prices.trading_date IS
'한국 주식시장의 거래일.';
COMMENT ON COLUMN daily_prices.change_rate IS
'해당 거래일의 종가 등락률(%).';
COMMENT ON COLUMN daily_prices.collected_at IS
'이 행을 수집해 적재한 시각. 시스템 표준 시각은 UTC.';

COMMENT ON TABLE market_indices IS
'국내 시장 지수의 일별 시세와 거래 지표.';
COMMENT ON COLUMN market_indices.market_name IS
'지수 또는 시장 식별 이름.';

COMMENT ON TABLE raw_material_prices IS
'예측 피처로 사용하는 원자재별 일별 가격 시계열.';
COMMENT ON COLUMN raw_material_prices.material_name IS
'원자재 식별자. 예: wti_crude, gold_futures, copper.';

COMMENT ON TABLE fred_financial_indices IS
'FRED에서 수집하는 거시·금융 지표의 관측 시계열.';
COMMENT ON COLUMN fred_financial_indices.observation_date IS
'지표의 관측 기준일이며 수집 시각과 다를 수 있다.';

COMMENT ON TABLE exchange_rates IS
'예측 피처로 사용하는 통화 쌍별 환율 시계열.';
COMMENT ON COLUMN exchange_rates.currency_pair IS
'환율 통화 쌍 식별자. 예: USD/KRW.';

COMMENT ON TABLE interest_rates IS
'국가별 기준 금리 관측값.';
COMMENT ON COLUMN interest_rates.effective_date IS
'해당 금리 값이 적용되는 기준일.';

COMMENT ON TABLE feature_snapshots IS
'Predictor가 사용하는 재현 가능한 입력 피처 스냅샷. 원천 시세 대신 이 테이블을 읽는다.';
COMMENT ON COLUMN feature_snapshots.subject_type IS
'스냅샷 대상 종류. STOCK 또는 MARKET.';
COMMENT ON COLUMN feature_snapshots.subject_code IS
'대상 종목 또는 시장의 식별 코드.';
COMMENT ON COLUMN feature_snapshots.reference_date IS
'피처가 계산된 기준 거래일.';
COMMENT ON COLUMN feature_snapshots.feature_schema_version IS
'features JSON 구조를 정의하는 피처 스키마 버전.';
COMMENT ON COLUMN feature_snapshots.features IS
'해당 스키마 버전으로 계산한 피처 이름과 값의 JSON 객체.';
COMMENT ON COLUMN feature_snapshots.completeness IS
'입력 피처 완전성 비율. 0에서 1 사이이며 결측 피처는 보간 여부와 별도로 기록한다.';
COMMENT ON COLUMN feature_snapshots.missing_features IS
'누락된 피처 이름 및 필요 시 누락 사유를 담는 JSON 배열.';
COMMENT ON COLUMN feature_snapshots.stale_features IS
'지연 또는 오래된 피처 정보를 담는 JSON 배열. 비핵심 외부 지표의 최대 forward-fill 정책을 적용한 결과를 기록한다.';
COMMENT ON COLUMN feature_snapshots.source_snapshot_dates IS
'각 피처 값의 출처가 된 원천 관측일을 피처 이름별로 기록하는 JSON 객체.';
COMMENT ON COLUMN feature_snapshots.collected_at IS
'이 스냅샷을 생성해 적재한 시각. 시스템 표준 시각은 UTC.';

COMMENT ON TABLE model_registry IS
'모델 버전, 학습 범위, 피처 스키마, 검증 상태와 외부 모델 아티팩트 참조 정보를 관리한다. 모델 바이너리는 DB에 저장하지 않는다.';
COMMENT ON COLUMN model_registry.model_version IS
'모델의 불변 버전 식별자.';
COMMENT ON COLUMN model_registry.feature_schema_version IS
'이 모델이 입력으로 기대하는 피처 스키마 버전.';
COMMENT ON COLUMN model_registry.artifact_path IS
'공유 아티팩트 디렉터리에 저장된 모델 파일의 경로.';
COMMENT ON COLUMN model_registry.artifact_sha256 IS
'모델 아티팩트 무결성 확인에 사용하는 SHA-256 체크섬.';
COMMENT ON COLUMN model_registry.status IS
'모델 등록·검증·운영 상태. REGISTERED, VALIDATED, ACTIVE, RETIRED 중 하나.';
COMMENT ON COLUMN model_registry.metadata IS
'검증 요약 등 모델 버전에 부가되는 구조화 메타데이터 JSON 객체.';

COMMENT ON TABLE predictions IS
'종목별 기준일·모델·피처 스키마·Horizon 조합의 예측 결과 또는 예측 제외 기록.';
COMMENT ON COLUMN predictions.base_date IS
'예측 입력에 사용한 피처 스냅샷의 기준일.';
COMMENT ON COLUMN predictions.horizon_code IS
'예측 Horizon. 1D, 2D, 3D는 거래일 기준이며 1M, 3M은 약 1개월, 3개월.';
COMMENT ON COLUMN predictions.target_date IS
'예측 목표 거래일. 1M/3M은 기준일에 자연월을 더한 뒤 휴일이면 다음 거래일로 조정한다.';
COMMENT ON COLUMN predictions.center_change_rate IS
'기준 종가 대비 예측 종가 등락률 중심 추정치(%).';
COMMENT ON COLUMN predictions.lower_change_rate IS
'기준 종가 대비 예측 종가 등락률 하한(%).';
COMMENT ON COLUMN predictions.upper_change_rate IS
'기준 종가 대비 예측 종가 등락률 상한(%).';
COMMENT ON COLUMN predictions.nominal_coverage IS
'예측 구간의 명목 커버리지 비율. 기본값 0.8은 80%를 의미하며 개별 예측의 정답 확률이 아니다.';
COMMENT ON COLUMN predictions.confidence_grade IS
'구간 정밀도, 과거 검증 안정성, 입력 완전성을 종합한 등급. High, Medium, Low 또는 예측 제외 시 N/A; 정답 확률을 뜻하지 않는다.';
COMMENT ON COLUMN predictions.input_completeness IS
'예측에 사용한 입력 피처 완전성 비율(0~1).';
COMMENT ON COLUMN predictions.missing_reason IS
'핵심 피처 누락 등 예측을 제공하지 못한 사유.';
COMMENT ON COLUMN predictions.stale_reason IS
'입력 피처의 지연 또는 오래된 값 사용과 관련된 사유.';
COMMENT ON COLUMN predictions.status IS
'예측 제공 상태. PROVIDED 또는 SKIPPED.';
COMMENT ON COLUMN predictions.generated_at IS
'예측 결과를 생성한 시각. 시스템 표준 시각은 UTC.';

COMMENT ON TABLE validation_summaries IS
'모델과 기준선의 Horizon별 워크포워드 검증 요약 지표.';
COMMENT ON COLUMN validation_summaries.baseline_type IS
'비교 기준선. PREVIOUS_CLOSE는 전일 종가 보존, MOVING_AVERAGE는 이동평균.';
COMMENT ON COLUMN validation_summaries.model_direction_accuracy IS
'예측 모델의 방향 정확도. 검증 구간에서 계산한 측정값.';
COMMENT ON COLUMN validation_summaries.model_rmse IS
'예측 모델의 등락률 RMSE.';
COMMENT ON COLUMN validation_summaries.baseline_direction_accuracy IS
'기준선의 방향 정확도.';
COMMENT ON COLUMN validation_summaries.baseline_rmse IS
'기준선의 등락률 RMSE.';
COMMENT ON COLUMN validation_summaries.metrics IS
'추가 검증 지표를 저장하는 JSON 객체.';

COMMENT ON TABLE batch_executions IS
'Daily, Crawler, Predictor 배치 실행 단위의 상태와 처리 결과 이력.';
COMMENT ON COLUMN batch_executions.module_name IS
'실행 단위. DAILY, CRAWLER 또는 PREDICTOR.';
COMMENT ON COLUMN batch_executions.status IS
'실행 상태. RUNNING, SUCCESS, FAILED 또는 SKIPPED.';
COMMENT ON COLUMN batch_executions.trading_date IS
'배치가 처리 대상으로 삼은 한국 시장 거래일. 휴장일 실행은 NULL일 수 있다.';
COMMENT ON COLUMN batch_executions.started_at IS
'배치 시작 시각. 시스템 표준 시각은 UTC.';
COMMENT ON COLUMN batch_executions.finished_at IS
'배치 종료 시각. 진행 중이면 NULL.';
COMMENT ON COLUMN batch_executions.details IS
'수집·예측 요약 등 배치별 부가 정보를 담는 JSON 객체.';

COMMENT ON TABLE data_quality_status IS
'종목·기준일별 데이터 완전성, 신선도 및 예측 적격성 상태.';
COMMENT ON COLUMN data_quality_status.completeness IS
'해당 기준일 입력 피처의 완전성 비율(0~1).';
COMMENT ON COLUMN data_quality_status.status IS
'데이터 품질 상태. OK, DELAYED, INCOMPLETE 또는 EXCLUDED.';
COMMENT ON COLUMN data_quality_status.reason IS
'누락, 지연 또는 예측 제외 상태의 상세 사유.';

COMMENT ON TABLE users IS
'인증 및 관심종목 소유권에 사용하는 사용자 계정.';
COMMENT ON COLUMN users.password_hash IS
'평문이 아닌 단방향 비밀번호 해시.';
COMMENT ON COLUMN users.role IS
'접근 제어 역할. USER 또는 ADMIN.';

COMMENT ON TABLE watchlists IS
'사용자별 관심종목 연결. 사용자와 종목 조합을 기본키로 중복 등록을 방지한다.';
COMMENT ON COLUMN watchlists.created_at IS
'사용자가 해당 종목을 관심종목에 등록한 시각. 시스템 표준 시각은 UTC.';
