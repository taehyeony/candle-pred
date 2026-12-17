CREATE TABLE stocks (
    standard_code VARCHAR(50) PRIMARY KEY,
    short_code VARCHAR(20) NOT NULL,
    kor_name VARCHAR(240) NOT NULL,
    market_type VARCHAR(20) NOT NULL,
    sector VARCHAR(100),
    industry VARCHAR(100),
    listing_date DATE,
    trading_status VARCHAR(20) NOT NULL DEFAULT 'NORMAL',
    settlement_month VARCHAR(20),
    representative VARCHAR(100),
    homepage TEXT,
    region TEXT,
    delisting_date DATE,
    delisting_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_stocks_market_type CHECK (market_type IN ('KOSPI', 'KOSDAQ', 'KONEX')),
    CONSTRAINT chk_stocks_trading_status CHECK (trading_status IN ('NORMAL', 'SUSPENDED', 'DELISTED'))
);

CREATE UNIQUE INDEX uq_stocks_short_code
    ON stocks(short_code);

CREATE TABLE daily_prices (
    standard_code VARCHAR(50) NOT NULL,
    trading_date DATE NOT NULL,
    open NUMERIC(15,4) NOT NULL,
    high NUMERIC(15,4) NOT NULL,
    low NUMERIC(15,4) NOT NULL,
    close NUMERIC(15,4) NOT NULL,
    volume BIGINT NOT NULL,
    trading_value BIGINT NOT NULL,
    change_rate NUMERIC(10,4) NOT NULL,
    bps NUMERIC(15,4),
    per NUMERIC(10,4),
    pbr NUMERIC(10,4),
    eps NUMERIC(15,4),
    dividend_yield NUMERIC(10,4),
    dps NUMERIC(15,4),
    collected_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (standard_code, trading_date),
    CONSTRAINT fk_daily_prices_stock
        FOREIGN KEY (standard_code) REFERENCES stocks(standard_code) ON DELETE CASCADE
);

CREATE INDEX idx_daily_prices_trading_date ON daily_prices(trading_date);

CREATE TABLE market_indices (
    trading_date DATE NOT NULL,
    market_name VARCHAR(50) NOT NULL,
    open NUMERIC(15,4) NOT NULL,
    high NUMERIC(15,4) NOT NULL,
    low NUMERIC(15,4) NOT NULL,
    close NUMERIC(15,4) NOT NULL,
    volume BIGINT,
    change_rate NUMERIC(10,4) NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (trading_date, market_name)
);

CREATE TABLE raw_material_prices (
    material_name VARCHAR(50) NOT NULL,
    trading_date DATE NOT NULL,
    price NUMERIC(15,4) NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (material_name, trading_date)
);

CREATE TABLE fred_financial_indices (
    index_name VARCHAR(50) NOT NULL,
    observation_date DATE NOT NULL,
    value NUMERIC(15,4) NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (index_name, observation_date)
);

CREATE TABLE exchange_rates (
    trading_date DATE NOT NULL,
    currency_pair VARCHAR(20) NOT NULL,
    rate NUMERIC(15,8) NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (trading_date, currency_pair)
);

CREATE TABLE interest_rates (
    effective_date DATE NOT NULL,
    country VARCHAR(10) NOT NULL,
    rate NUMERIC(8,4) NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (effective_date, country)
);

CREATE TABLE feature_snapshots (
    subject_type VARCHAR(20) NOT NULL,
    subject_code VARCHAR(50) NOT NULL,
    reference_date DATE NOT NULL,
    feature_schema_version VARCHAR(50) NOT NULL,
    features JSONB NOT NULL,
    completeness NUMERIC(5,4) NOT NULL,
    missing_features JSONB NOT NULL DEFAULT '[]'::jsonb,
    stale_features JSONB NOT NULL DEFAULT '[]'::jsonb,
    source_snapshot_dates JSONB NOT NULL DEFAULT '{}'::jsonb,
    collected_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (subject_type, subject_code, reference_date, feature_schema_version),
    CONSTRAINT chk_feature_snapshot_subject_type CHECK (subject_type IN ('STOCK', 'MARKET')),
    CONSTRAINT chk_feature_snapshot_completeness CHECK (completeness BETWEEN 0 AND 1)
);

CREATE INDEX idx_feature_snapshots_lookup
    ON feature_snapshots(subject_type, subject_code, reference_date DESC, feature_schema_version);

CREATE TABLE model_registry (
    model_version VARCHAR(50) PRIMARY KEY,
    model_name VARCHAR(100) NOT NULL,
    training_start_date DATE NOT NULL,
    training_end_date DATE NOT NULL,
    feature_schema_version VARCHAR(50) NOT NULL,
    artifact_path TEXT NOT NULL,
    artifact_sha256 CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'REGISTERED',
    registered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    CONSTRAINT chk_model_registry_status CHECK (status IN ('REGISTERED', 'VALIDATED', 'ACTIVE', 'RETIRED')),
    CONSTRAINT chk_model_registry_training_period CHECK (training_end_date >= training_start_date)
);

CREATE TABLE predictions (
    prediction_id BIGSERIAL PRIMARY KEY,
    standard_code VARCHAR(50) NOT NULL,
    model_version VARCHAR(50) NOT NULL,
    feature_schema_version VARCHAR(50) NOT NULL,
    base_date DATE NOT NULL,
    horizon_code VARCHAR(10) NOT NULL,
    target_date DATE NOT NULL,
    center_change_rate NUMERIC(10,6) NOT NULL,
    lower_change_rate NUMERIC(10,6) NOT NULL,
    upper_change_rate NUMERIC(10,6) NOT NULL,
    nominal_coverage NUMERIC(5,4) NOT NULL DEFAULT 0.8000,
    confidence_grade VARCHAR(10),
    confidence_description TEXT,
    input_completeness NUMERIC(5,4),
    missing_reason TEXT,
    stale_reason TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'PROVIDED',
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_predictions_stock FOREIGN KEY (standard_code)
        REFERENCES stocks(standard_code) ON DELETE CASCADE,
    CONSTRAINT fk_predictions_model FOREIGN KEY (model_version)
        REFERENCES model_registry(model_version),
    CONSTRAINT chk_predictions_horizon CHECK (horizon_code IN ('1D', '2D', '3D', '1M', '3M')),
    CONSTRAINT chk_predictions_confidence CHECK (confidence_grade IS NULL OR confidence_grade IN ('High', 'Medium', 'Low', 'N/A')),
    CONSTRAINT chk_predictions_status CHECK (status IN ('PROVIDED', 'SKIPPED')),
    CONSTRAINT chk_predictions_range CHECK (lower_change_rate <= center_change_rate AND center_change_rate <= upper_change_rate),
    CONSTRAINT uq_predictions UNIQUE (
        standard_code, model_version, feature_schema_version,
        base_date, horizon_code
    )
);

CREATE INDEX idx_predictions_stock_latest
    ON predictions(standard_code, base_date DESC, horizon_code);

CREATE TABLE validation_summaries (
    validation_id BIGSERIAL PRIMARY KEY,
    model_version VARCHAR(50) NOT NULL,
    market_type VARCHAR(20) NOT NULL,
    horizon_code VARCHAR(10) NOT NULL,
    validation_start_date DATE NOT NULL,
    validation_end_date DATE NOT NULL,
    baseline_type VARCHAR(30) NOT NULL,
    model_direction_accuracy NUMERIC(7,4),
    model_rmse NUMERIC(12,6),
    baseline_direction_accuracy NUMERIC(7,4),
    baseline_rmse NUMERIC(12,6),
    sample_count INTEGER,
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_validation_model FOREIGN KEY (model_version)
        REFERENCES model_registry(model_version),
    CONSTRAINT chk_validation_market_type CHECK (market_type IN ('ALL', 'KOSPI', 'KOSDAQ', 'KONEX')),
    CONSTRAINT chk_validation_horizon CHECK (horizon_code IN ('1D', '2D', '3D', '1M', '3M')),
    CONSTRAINT chk_validation_baseline CHECK (baseline_type IN ('PREVIOUS_CLOSE', 'MOVING_AVERAGE')),
    CONSTRAINT uq_validation_summary UNIQUE (
        model_version, market_type, horizon_code,
        validation_start_date, validation_end_date, baseline_type
    )
);

CREATE TABLE batch_executions (
    execution_id BIGSERIAL PRIMARY KEY,
    module_name VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    trading_date DATE,
    collected_count INTEGER,
    predicted_count INTEGER,
    missing_count INTEGER,
    error_message TEXT,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    CONSTRAINT chk_batch_module CHECK (module_name IN ('DAILY', 'CRAWLER', 'PREDICTOR')),
    CONSTRAINT chk_batch_status CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED', 'SKIPPED'))
);

CREATE INDEX idx_batch_executions_started
    ON batch_executions(started_at DESC);

CREATE TABLE data_quality_status (
    standard_code VARCHAR(50) NOT NULL,
    reference_date DATE NOT NULL,
    last_collected_at TIMESTAMPTZ,
    completeness NUMERIC(5,4),
    missing_count INTEGER NOT NULL DEFAULT 0,
    stale_count INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(20) NOT NULL,
    reason TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (standard_code, reference_date),
    CONSTRAINT fk_data_quality_stock FOREIGN KEY (standard_code)
        REFERENCES stocks(standard_code) ON DELETE CASCADE,
    CONSTRAINT chk_data_quality_status CHECK (status IN ('OK', 'DELAYED', 'INCOMPLETE', 'EXCLUDED'))
);

CREATE TABLE users (
    user_id BIGSERIAL PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    password_hash TEXT NOT NULL,
    display_name VARCHAR(100),
    role VARCHAR(20) NOT NULL DEFAULT 'USER',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT chk_users_role CHECK (role IN ('USER', 'ADMIN'))
);

CREATE TABLE watchlists (
    user_id BIGINT NOT NULL,
    standard_code VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, standard_code),
    CONSTRAINT fk_watchlists_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_watchlists_stock FOREIGN KEY (standard_code)
        REFERENCES stocks(standard_code) ON DELETE CASCADE
);
