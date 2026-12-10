CREATE TABLE meridian.daily_price (
    source text NOT NULL,
    ticker text NOT NULL,
    venue text NOT NULL,
    currency text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    day date NOT NULL,
    open numeric NOT NULL CHECK (open > 0),
    high numeric NOT NULL,
    low numeric NOT NULL CHECK (low > 0),
    close numeric NOT NULL CHECK (close > 0),
    volume bigint CHECK (volume >= 0),
    retrieved_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source, ticker, venue, currency, day),
    CHECK (high >= greatest(open, close) AND low <= least(open, close))
);
GRANT SELECT, INSERT, UPDATE ON meridian.daily_price TO meridian_engine;
