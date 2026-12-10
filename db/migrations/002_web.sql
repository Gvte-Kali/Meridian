CREATE TABLE meridian.web_admin (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    username text NOT NULL,
    password_hash text NOT NULL
);
CREATE TABLE meridian.web_session (
    digest text PRIMARY KEY,
    expires_at timestamptz NOT NULL
);
CREATE TABLE meridian.login_attempt (
    attempted_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE meridian.instrument (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source text NOT NULL,
    ticker text NOT NULL,
    venue text NOT NULL,
    currency text NOT NULL,
    name text NOT NULL,
    isin text,
    country text NOT NULL,
    sector text NOT NULL,
    asset_type text NOT NULL,
    provider_symbol text,
    active boolean NOT NULL DEFAULT true,
    UNIQUE (source, ticker, venue, currency)
);
CREATE TABLE meridian.activity (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind text NOT NULL,
    status text NOT NULL,
    detail text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON meridian.activity (kind, created_at DESC);
CREATE TABLE meridian.settings (
    key text PRIMARY KEY,
    value jsonb NOT NULL
);
CREATE TABLE meridian.portfolio (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE,
    kind text NOT NULL CHECK (kind IN ('PEA', 'CTO'))
);
CREATE TABLE meridian.operation (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    portfolio_id bigint NOT NULL REFERENCES meridian.portfolio,
    instrument_id bigint NOT NULL REFERENCES meridian.instrument,
    day date NOT NULL,
    kind text NOT NULL CHECK (kind IN ('buy', 'sell', 'dividend')),
    quantity numeric(24,8) NOT NULL CHECK (quantity >= 0),
    price numeric(24,8) NOT NULL CHECK (price > 0),
    fee numeric(24,8) NOT NULL CHECK (fee >= 0),
    fx numeric(24,8) NOT NULL CHECK (fx > 0)
);
CREATE INDEX ON meridian.operation (portfolio_id, day, id);
CREATE TABLE meridian.model_snapshot (
    instrument_id bigint NOT NULL REFERENCES meridian.instrument,
    as_of date NOT NULL,
    kind text NOT NULL CHECK (kind IN ('valuation', 'score')),
    source text NOT NULL,
    inputs jsonb NOT NULL,
    result jsonb NOT NULL,
    PRIMARY KEY (instrument_id, as_of, kind)
);
CREATE TABLE meridian.report_archive (
    edition text NOT NULL,
    day date NOT NULL,
    payload jsonb NOT NULL,
    PRIMARY KEY (edition, day)
);
GRANT SELECT, INSERT ON meridian.web_admin TO meridian_engine;
GRANT SELECT, INSERT, DELETE ON meridian.web_session, meridian.login_attempt TO meridian_engine;
GRANT SELECT, INSERT, UPDATE, DELETE ON meridian.instrument, meridian.settings TO meridian_engine;
GRANT SELECT, INSERT ON meridian.activity, meridian.portfolio, meridian.operation TO meridian_engine;
GRANT SELECT, INSERT, UPDATE ON meridian.model_snapshot, meridian.report_archive TO meridian_engine;
