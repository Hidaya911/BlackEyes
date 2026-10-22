"""Public tables are backend-only; Supabase API roles must never access rows."""
from sqlalchemy import text


TABLES_SQL = """
SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
       pg_get_userbyid(c.relowner) AS owner,
       (r.rolsuper OR r.rolbypassrls OR
        (c.relowner = r.oid AND NOT c.relforcerowsecurity)) AS backend_safe
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_roles r ON r.rolname = current_user
WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
ORDER BY c.relname
"""


def protect_public_tables(connection):
    """Transactional and repeatable; never change rows or force owner RLS."""
    tables = connection.execute(text(TABLES_SQL)).mappings().all()
    unsafe = [row['relname'] for row in tables if not row['backend_safe']]
    if unsafe:
        raise RuntimeError('Backend role cannot safely bypass RLS for: ' + ', '.join(unsafe))
    roles = connection.execute(text(
        "SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated') ORDER BY rolname"
    )).scalars().all()
    quote = connection.dialect.identifier_preparer.quote
    for row in tables:
        table = 'public.' + quote(row['relname'])
        connection.execute(text(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY'))
        if roles:
            # A restrictive policy also blocks any pre-existing permissive policy.
            connection.execute(text(f'DROP POLICY IF EXISTS blackeyes_block_data_api ON {table}'))
            connection.execute(text(
                f'CREATE POLICY blackeyes_block_data_api ON {table} AS RESTRICTIVE '
                f'FOR ALL TO {", ".join(quote(role) for role in roles)} '
                'USING (false) WITH CHECK (false)'
            ))
    return len(tables)
