-- SIMULATED. Raw identifiers are private to the bank.
CREATE TABLE IF NOT EXISTS customer (
 cif text PRIMARY KEY, customer_name text NOT NULL, mobile text NOT NULL,
 fd_balance numeric, fd_rate_pct numeric, fd_maturity date,
 loan_balance numeric, emi_amount numeric, emis_paid integer, emis_left integer, emi_due date,
 cc_last4 text CHECK(cc_last4 ~ '^[0-9]{4}$'), cc_type text,
 cc_outstanding numeric, cc_limit numeric, cc_due date, cc_bill date
);
CREATE TABLE IF NOT EXISTS card_product (
 account_type text PRIMARY KEY, debit_product text NOT NULL
);
CREATE TABLE IF NOT EXISTS savings (
 account_no text PRIMARY KEY, cif text NOT NULL REFERENCES customer,
 slot integer NOT NULL CHECK(slot BETWEEN 1 AND 3),
 account_type text NOT NULL REFERENCES card_product, balance numeric NOT NULL CHECK(balance>=0),
 UNIQUE(cif,slot)
);
CREATE TABLE IF NOT EXISTS debit_card (
 card_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 cif text UNIQUE NOT NULL REFERENCES customer, last4 text NOT NULL CHECK(last4 ~ '^[0-9]{4}$')
);
CREATE TABLE IF NOT EXISTS card_controls (
 card_id bigint PRIMARY KEY REFERENCES debit_card,
 block_state text NOT NULL DEFAULT 'UNBLOCKED' CHECK(block_state IN ('UNBLOCKED','TEMPORARY','PERMANENT')),
 ecom boolean NOT NULL, pos boolean NOT NULL, atm boolean NOT NULL
);
CREATE TABLE IF NOT EXISTS bank_transaction (
 source_row integer PRIMARY KEY, account_no text NOT NULL REFERENCES savings,
 txn_date date NOT NULL, description text NOT NULL, txn_type text NOT NULL CHECK(txn_type IN ('Credit','Debit')),
 amount numeric NOT NULL CHECK(amount>0)
);
CREATE OR REPLACE VIEW debit_product_candidates AS
 SELECT d.card_id,s.slot,s.account_type,p.debit_product
 FROM debit_card d JOIN savings s USING(cif) JOIN card_product p USING(account_type);
CREATE OR REPLACE VIEW savings_labels AS
 SELECT cif,slot,right(account_no,4) AS last4,balance,account_type FROM savings;

-- One customer can hold multiple cards. Never infer a savings linkage.
ALTER TABLE debit_card DROP CONSTRAINT IF EXISTS debit_card_cif_key;
CREATE UNIQUE INDEX IF NOT EXISTS debit_owner_label ON debit_card(cif,last4);

CREATE TABLE IF NOT EXISTS keypad_credential (
 customer_id uuid PRIMARY KEY, cif text UNIQUE NOT NULL REFERENCES customer,
 salt bytea NOT NULL, digest bytea NOT NULL,
 failures integer NOT NULL DEFAULT 0, locked_until timestamptz
);
CREATE TABLE IF NOT EXISTS verified_call (
 call_id uuid PRIMARY KEY, customer_id uuid NOT NULL REFERENCES keypad_credential,
 nonce uuid NOT NULL, expires_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS pending_action (
 call_id uuid PRIMARY KEY REFERENCES verified_call ON DELETE CASCADE,
 customer_id uuid NOT NULL REFERENCES keypad_credential, request_id uuid UNIQUE NOT NULL,
 action text NOT NULL, last4 text NOT NULL CHECK(last4 ~ '^[0-9]{4}$'),
 expires_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS card_write (
 request_id uuid PRIMARY KEY, card_id bigint NOT NULL REFERENCES debit_card,
 action text NOT NULL, before_state jsonb NOT NULL, after_state jsonb NOT NULL,
 recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE IF NOT EXISTS audit_event (
 event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 call_id uuid NOT NULL, event text NOT NULL, detail text, request_id uuid,
 last4 text CHECK(last4 ~ '^[0-9]{4}$')
);
CREATE INDEX IF NOT EXISTS call_events ON audit_event(call_id,event_id);
CREATE OR REPLACE FUNCTION reject_audit_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 RAISE EXCEPTION 'audit events are append-only';
END
$$;
CREATE OR REPLACE TRIGGER append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_event
 FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_change();

-- SIMULATED. Each dialogue event carries only a closed category and language.
ALTER TABLE audit_event ADD COLUMN IF NOT EXISTS language text;
ALTER TABLE audit_event DROP CONSTRAINT IF EXISTS audit_event_language_check;
ALTER TABLE audit_event ADD CONSTRAINT audit_event_language_check
 CHECK (language IN ('en','hi','hinglish','bn','gu','kn','ml','mr','pa','ta','te'));
ALTER TABLE audit_event ADD COLUMN IF NOT EXISTS reason text;
CREATE TABLE IF NOT EXISTS transfer (
 call_id uuid PRIMARY KEY,
 offer_id bigint UNIQUE NOT NULL REFERENCES audit_event(event_id),
 ticket uuid UNIQUE NOT NULL, team text NOT NULL
 CHECK(team IN ('General','Loans','Cards','Card Disputes','Fraud')),
 verified boolean NOT NULL,
 receipt uuid UNIQUE, agent uuid,
 CHECK(agent IS NULL OR receipt IS NOT NULL)
);

-- Migrate existing SIMULATED ticket names without changing the event log.
ALTER TABLE transfer ADD COLUMN IF NOT EXISTS summary text[] NOT NULL DEFAULT '{}';
ALTER TABLE transfer DROP CONSTRAINT IF EXISTS transfer_team_check;
UPDATE transfer SET team='Disputes' WHERE team='Card Disputes';
ALTER TABLE transfer ADD CONSTRAINT transfer_team_check CHECK(team IN
 ('Accounts & Deposits','Cards','Disputes','Fraud','Loans','Payments','Investments & Insurance','General'));

CREATE OR REPLACE VIEW journey AS
WITH last_turn AS (
 SELECT DISTINCT ON (call_id) call_id,language,reason,detail
 FROM audit_event WHERE event='dialogue' ORDER BY call_id,event_id DESC
), counts AS (
 SELECT call_id,
 count(*) FILTER (WHERE event='dialogue' AND detail='clarify') AS clarifications,
 count(*) FILTER (WHERE event='error' OR
   (event='verification_result' AND detail<>'VERIFIED')) AS failures,
 count(*) FILTER (WHERE event='delivery_attempt') AS attempts
 FROM audit_event GROUP BY call_id
)
SELECT call_id,language,reason,clarifications,failures,attempts,
 detail NOT IN ('read','answer','applied','cancelled') OR ticket IS NOT NULL AS unresolved,
 clarifications>=2 OR failures>0 OR attempts>1 OR reason='Repeated confusion' AS high_friction
FROM last_turn JOIN counts USING(call_id) LEFT JOIN transfer USING(call_id);

CREATE OR REPLACE VIEW journey_report AS
 SELECT language,reason,count(*) AS calls,
 count(*) FILTER (WHERE unresolved) AS unresolved,
 count(*) FILTER (WHERE high_friction) AS high_friction,
 sum(clarifications)::bigint AS clarifications,
 NULL::numeric AS median_audio_ms
 FROM journey GROUP BY language,reason;

-- SIMULATED 12d. Old receipts may describe connection-local controls.
-- Only the durable writer can attest to the new provenance.
ALTER TABLE card_write ADD COLUMN IF NOT EXISTS durable boolean NOT NULL DEFAULT false;
ALTER TABLE keypad_credential ADD COLUMN IF NOT EXISTS issued boolean NOT NULL DEFAULT false;
ALTER TABLE card_controls ADD COLUMN IF NOT EXISTS revision bigint NOT NULL DEFAULT 0;
ALTER TABLE pending_action ADD COLUMN IF NOT EXISTS revision bigint;
