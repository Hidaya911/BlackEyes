-- Supabase SQL Editor fallback when pooler connections are unavailable.
-- Backend must use the same owner/BYPASSRLS role verified by the Python audit.
-- Changes security metadata only, never application rows. Safe to repeat.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '60s';
DO $$
DECLARE
    t record;
    api_roles text;
BEGIN
    SELECT string_agg(quote_ident(rolname), ', ' ORDER BY rolname)
      INTO api_roles FROM pg_roles WHERE rolname IN ('anon', 'authenticated');
    FOR t IN
        SELECT c.relname, c.relowner, c.relforcerowsecurity
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
        ORDER BY c.relname
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_roles r WHERE r.rolname = current_user
            AND (r.rolsuper OR r.rolbypassrls OR
                 (r.oid = t.relowner AND NOT t.relforcerowsecurity))
        ) THEN
            RAISE EXCEPTION 'Unsafe database role for table %', t.relname;
        END IF;
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.relname);
        IF api_roles IS NOT NULL THEN
            EXECUTE format('DROP POLICY IF EXISTS blackeyes_block_data_api ON public.%I', t.relname);
            EXECUTE format(
                'CREATE POLICY blackeyes_block_data_api ON public.%I AS RESTRICTIVE FOR ALL TO %s USING (false) WITH CHECK (false)',
                t.relname, api_roles);
        END IF;
    END LOOP;
END;
$$;
COMMIT;

-- Every returned table should have rls_enabled = true.
SELECT c.relname AS table_name, c.relrowsecurity AS rls_enabled
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
ORDER BY c.relname;
