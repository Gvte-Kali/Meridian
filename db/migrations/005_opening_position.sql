ALTER TABLE meridian.operation DROP CONSTRAINT operation_kind_check;
ALTER TABLE meridian.operation ADD CONSTRAINT operation_kind_check
    CHECK (kind IN ('opening', 'buy', 'sell', 'dividend'));
CREATE UNIQUE INDEX operation_one_opening_per_listing
    ON meridian.operation (portfolio_id, instrument_id) WHERE kind = 'opening';
