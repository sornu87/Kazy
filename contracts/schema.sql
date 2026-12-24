-- Logical PostgreSQL draft; review and implement with Django migrations.
-- No production credentials, no real user data.
CREATE TABLE account (
 id uuid PRIMARY KEY, phone_e164 text UNIQUE NOT NULL, display_name text NOT NULL,
 role text NOT NULL CHECK(role IN ('CLIENT','PROVIDER','OPERATIONS','FINANCE','ADMIN')),
 verified_at timestamptz, consent_version text, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE address (id uuid PRIMARY KEY, account_id uuid NOT NULL REFERENCES account(id), label text NOT NULL, address_text text NOT NULL, zone text NOT NULL, created_at timestamptz DEFAULT now());
CREATE TABLE provider (id uuid PRIMARY KEY, account_id uuid UNIQUE NOT NULL REFERENCES account(id), status text NOT NULL CHECK(status IN ('PENDING','APPROVED','REJECTED','SUSPENDED')), bio text, zone text NOT NULL);
CREATE TABLE provider_document (id uuid PRIMARY KEY, provider_id uuid NOT NULL REFERENCES provider(id), object_key text NOT NULL UNIQUE, document_type text NOT NULL, status text NOT NULL, reviewed_by uuid REFERENCES account(id), reviewed_at timestamptz);
CREATE TABLE category (id uuid PRIMARY KEY, name text NOT NULL, active boolean NOT NULL DEFAULT true);
CREATE TABLE service (id uuid PRIMARY KEY, category_id uuid NOT NULL REFERENCES category(id), name text NOT NULL, active boolean NOT NULL DEFAULT true);
CREATE TABLE provider_service (id uuid PRIMARY KEY, provider_id uuid NOT NULL REFERENCES provider(id), service_id uuid NOT NULL REFERENCES service(id), rate_minor bigint NOT NULL CHECK(rate_minor>=0), currency char(3) NOT NULL DEFAULT 'MZN' CHECK(currency='MZN'), active boolean DEFAULT true, UNIQUE(provider_id,service_id));
CREATE TABLE availability (id uuid PRIMARY KEY, provider_id uuid NOT NULL REFERENCES provider(id), starts_at timestamptz NOT NULL, ends_at timestamptz NOT NULL, CHECK(ends_at>starts_at));
CREATE TABLE quote (id uuid PRIMARY KEY, client_id uuid NOT NULL REFERENCES account(id), provider_service_id uuid NOT NULL REFERENCES provider_service(id), start_at timestamptz NOT NULL, end_at timestamptz NOT NULL, subtotal_minor bigint NOT NULL CHECK(subtotal_minor>=0), fee_minor bigint NOT NULL DEFAULT 0 CHECK(fee_minor>=0), tax_minor bigint NOT NULL DEFAULT 0 CHECK(tax_minor>=0), discount_minor bigint NOT NULL DEFAULT 0 CHECK(discount_minor>=0), total_minor bigint NOT NULL CHECK(total_minor>=0), currency char(3) NOT NULL CHECK(currency='MZN'), expires_at timestamptz NOT NULL, CHECK(end_at>start_at), CHECK(total_minor=subtotal_minor+fee_minor+tax_minor-discount_minor));
CREATE TABLE booking (id uuid PRIMARY KEY, quote_id uuid UNIQUE NOT NULL REFERENCES quote(id), client_id uuid NOT NULL REFERENCES account(id), provider_id uuid NOT NULL REFERENCES provider(id), address_id uuid NOT NULL REFERENCES address(id), address_snapshot jsonb NOT NULL, starts_at timestamptz NOT NULL, ends_at timestamptz NOT NULL, status text NOT NULL CHECK(status IN ('REQUESTED','CONFIRMED','DECLINED','EXPIRED','CANCELLED','IN_PROGRESS','COMPLETED','DISPUTED')), created_at timestamptz NOT NULL DEFAULT now(), CHECK(ends_at>starts_at));
-- A separate atomic lock/hold supports availability; active interval exclusion depends on btree_gist extension.
CREATE TABLE booking_hold (id uuid PRIMARY KEY, booking_id uuid UNIQUE NOT NULL REFERENCES booking(id), provider_id uuid NOT NULL REFERENCES provider(id), interval_start timestamptz NOT NULL, interval_end timestamptz NOT NULL, active boolean NOT NULL DEFAULT true, CHECK(interval_end>interval_start));
-- Deployment decision: ensure btree_gist availability before migration.
CREATE EXTENSION IF NOT EXISTS btree_gist;
ALTER TABLE booking_hold ADD CONSTRAINT no_overlapping_active_holds EXCLUDE USING gist (provider_id WITH =, tstzrange(interval_start,interval_end,'[)') WITH &&) WHERE (active);
CREATE TABLE booking_event (id uuid PRIMARY KEY, booking_id uuid NOT NULL REFERENCES booking(id), actor_id uuid REFERENCES account(id), from_state text, to_state text NOT NULL, reason text, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE payment (id uuid PRIMARY KEY, booking_id uuid NOT NULL REFERENCES booking(id), provider_name text NOT NULL, external_reference text UNIQUE, amount_minor bigint NOT NULL CHECK(amount_minor>=0), currency char(3) NOT NULL CHECK(currency='MZN'), status text NOT NULL, created_at timestamptz DEFAULT now());
CREATE TABLE payment_event (id uuid PRIMARY KEY, payment_id uuid NOT NULL REFERENCES payment(id), provider_name text NOT NULL, external_event_id text NOT NULL, event_type text NOT NULL, received_at timestamptz DEFAULT now(), UNIQUE(provider_name,external_event_id));
CREATE TABLE refund (id uuid PRIMARY KEY, payment_id uuid NOT NULL REFERENCES payment(id), amount_minor bigint NOT NULL CHECK(amount_minor>0), status text NOT NULL, reference text UNIQUE);
CREATE TABLE ledger_entry (id uuid PRIMARY KEY, provider_id uuid NOT NULL REFERENCES provider(id), booking_id uuid REFERENCES booking(id), amount_minor bigint NOT NULL CHECK(amount_minor<>0), currency char(3) NOT NULL CHECK(currency='MZN'), event_key text UNIQUE NOT NULL, entry_type text NOT NULL, created_at timestamptz DEFAULT now());
CREATE TABLE payout (id uuid PRIMARY KEY, provider_id uuid NOT NULL REFERENCES provider(id), amount_minor bigint NOT NULL CHECK(amount_minor>0), status text NOT NULL, approved_by uuid REFERENCES account(id), second_approval_by uuid REFERENCES account(id), reference text UNIQUE, CHECK(approved_by IS NULL OR second_approval_by IS NULL OR approved_by<>second_approval_by));
CREATE TABLE message (id uuid PRIMARY KEY, booking_id uuid NOT NULL REFERENCES booking(id), sender_id uuid NOT NULL REFERENCES account(id), body text NOT NULL, created_at timestamptz DEFAULT now());
CREATE TABLE review (id uuid PRIMARY KEY, booking_id uuid NOT NULL UNIQUE REFERENCES booking(id), client_id uuid NOT NULL REFERENCES account(id), rating smallint NOT NULL CHECK(rating BETWEEN 1 AND 5), body text, created_at timestamptz DEFAULT now());
CREATE TABLE support_case (id uuid PRIMARY KEY, booking_id uuid REFERENCES booking(id), reporter_id uuid NOT NULL REFERENCES account(id), assignee_id uuid REFERENCES account(id), state text NOT NULL, reason text NOT NULL, created_at timestamptz DEFAULT now());
CREATE TABLE audit_event (id uuid PRIMARY KEY, actor_id uuid REFERENCES account(id), action text NOT NULL, resource_type text NOT NULL, resource_id uuid, correlation_id uuid, created_at timestamptz DEFAULT now());
CREATE TABLE outbox (id uuid PRIMARY KEY, event_type text NOT NULL, aggregate_id uuid NOT NULL, payload jsonb NOT NULL, created_at timestamptz DEFAULT now(), processed_at timestamptz);
CREATE TABLE idempotency_key (account_id uuid NOT NULL REFERENCES account(id), operation text NOT NULL, key text NOT NULL, request_hash text NOT NULL, response jsonb, expires_at timestamptz NOT NULL, PRIMARY KEY(account_id,operation,key));
CREATE INDEX booking_client_status ON booking(client_id,status);
CREATE INDEX booking_provider_status ON booking(provider_id,status);
CREATE INDEX ledger_provider_date ON ledger_entry(provider_id,created_at);
-- Cross-table invariants (ownership, quote/provider/price consistency, refund caps, payout available balance,
-- review completion, events/ledger append-only) must be enforced in transactional domain services and DB rights.
-- Auth credential/OTP/session, notification preferences and document scan details to be designed in Django.
