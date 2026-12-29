-- Larkspur assistant schema. Run as the owner role (migrations, indexing).
-- Two layers of access control on chunks:
--   1. the app's WHERE clause (src/larkspur/acl.py sql_filter)
--   2. Row-Level Security below, driven by per-transaction settings the app sets from the verified token.
-- The app connects as larkspur_app, which is not the table owner, so RLS always applies to it.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id        text PRIMARY KEY,
    doc_id          text NOT NULL,
    clause_id       text NOT NULL,
    clause_code     text NOT NULL,
    title           text NOT NULL,
    heading         text NOT NULL,
    text            text NOT NULL,
    country         text NOT NULL CHECK (country IN ('IE', 'DE', 'FR', 'NL', 'ALL')),
    language        text NOT NULL,
    doc_type        text NOT NULL,
    product         text NOT NULL,
    teams           text[] NOT NULL DEFAULT '{}',
    classification  text NOT NULL CHECK (classification IN ('public', 'internal', 'confidential', 'restricted')),
    effective_from  date NOT NULL,
    effective_to    date,
    supersedes      text,
    amends          text,
    embedder        text NOT NULL,
    embedding       vector NOT NULL,
    ingested_at     timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS chunks_acl ON chunks (country, classification);

ALTER TABLE chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE chunks FORCE ROW LEVEL SECURITY;

-- Missing settings give NULL, and NULL comparisons are not true, so an unset context reads nothing.
DROP POLICY IF EXISTS chunks_read ON chunks;
CREATE POLICY chunks_read ON chunks FOR SELECT USING (
    (
        country = ANY (string_to_array(current_setting('larkspur.countries', true), ','))
        OR (country = 'ALL' AND coalesce(current_setting('larkspur.countries', true), '') <> '')
    )
    AND (cardinality(teams) = 0 OR teams && string_to_array(current_setting('larkspur.teams', true), ','))
    AND classification = ANY (string_to_array(current_setting('larkspur.classifications', true), ','))
    AND effective_from <= nullif(current_setting('larkspur.as_of', true), '')::date
    AND (effective_to IS NULL OR effective_to >= nullif(current_setting('larkspur.as_of', true), '')::date)
);

-- The owner (indexer) bypasses nothing by accident: it gets an explicit write policy.
DROP POLICY IF EXISTS chunks_owner_all ON chunks;
CREATE POLICY chunks_owner_all ON chunks FOR ALL TO CURRENT_USER USING (true) WITH CHECK (true);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'larkspur_app') THEN
        CREATE ROLE larkspur_app LOGIN PASSWORD 'larkspur-app-dev';   -- local only; AWS uses Secrets Manager
    END IF;
END $$;
GRANT USAGE ON SCHEMA public TO larkspur_app;
GRANT SELECT ON chunks TO larkspur_app;
REVOKE INSERT, UPDATE, DELETE ON chunks FROM larkspur_app;
