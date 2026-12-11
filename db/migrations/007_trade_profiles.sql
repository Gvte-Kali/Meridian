CREATE TABLE meridian.tr_account_scope (
    account_label text PRIMARY KEY,
    profile_id bigint NOT NULL REFERENCES meridian.profile,
    pea_portfolio_id bigint REFERENCES meridian.portfolio,
    default_portfolio_id bigint REFERENCES meridian.portfolio,
    virtual boolean NOT NULL DEFAULT false
);

INSERT INTO meridian.tr_account_scope (account_label,profile_id)
SELECT DISTINCT account_label,(SELECT id FROM meridian.profile WHERE name='Meridian')
FROM meridian.tr_batch;
ALTER TABLE meridian.tr_batch ADD FOREIGN KEY (account_label) REFERENCES meridian.tr_account_scope;
CREATE INDEX ON meridian.tr_account_scope (profile_id);
CREATE INDEX ON meridian.tr_event (transaction_id);
GRANT SELECT, INSERT, UPDATE ON meridian.tr_account_scope TO meridian_engine;
