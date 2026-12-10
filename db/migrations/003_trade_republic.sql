CREATE TABLE meridian.tr_batch (
    id uuid PRIMARY KEY,
    account_label text NOT NULL,
    status text NOT NULL CHECK (status IN ('preview','committed','reverted')),
    staged jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    committed_at timestamptz,
    reverted_at timestamptz
);
CREATE TABLE meridian.tr_event (
    source text NOT NULL CHECK (source='trade_republic'),
    account_label text NOT NULL,
    transaction_id uuid NOT NULL,
    timestamp_key text NOT NULL,
    payload jsonb NOT NULL,
    PRIMARY KEY (source,account_label,transaction_id)
);
CREATE TABLE meridian.tr_batch_row (
    batch_id uuid NOT NULL REFERENCES meridian.tr_batch,
    source text NOT NULL,
    account_label text NOT NULL,
    transaction_id uuid NOT NULL,
    PRIMARY KEY (batch_id,transaction_id),
    FOREIGN KEY (source,account_label,transaction_id)
        REFERENCES meridian.tr_event (source,account_label,transaction_id)
);
CREATE INDEX ON meridian.tr_batch_row (source,account_label,transaction_id);
CREATE INDEX ON meridian.tr_batch (account_label,status);
GRANT SELECT, INSERT, UPDATE, DELETE ON meridian.tr_batch TO meridian_engine;
GRANT SELECT, INSERT ON meridian.tr_event, meridian.tr_batch_row TO meridian_engine;
