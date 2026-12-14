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
