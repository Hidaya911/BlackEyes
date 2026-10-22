"""Audit by default; --apply secures existing tables without Alembic adoption."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from database import engine
from rls_security import TABLES_SQL, protect_public_tables
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool
from sqlalchemy.exc import DBAPIError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--session-pooler', action='store_true',
                        help='Use Supabase session pooler port 5432 for this operation only.')
    args = parser.parse_args()
    target_engine = engine
    if args.session_pooler:
        if not (engine.url.host or '').endswith('.pooler.supabase.com'):
            raise RuntimeError('--session-pooler requires a Supabase pooler URL.')
        target_engine = create_engine(engine.url.set(port=5432), poolclass=NullPool,
                                      connect_args={'connect_timeout': 10})
    if target_engine.dialect.name != 'postgresql':
        raise RuntimeError('This security operation requires PostgreSQL.')
    with target_engine.begin() as connection:
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(text("SET LOCAL statement_timeout = '60s'"))
        rows = connection.execute(text(TABLES_SQL)).mappings().all()
        print(f'Public tables: {len(rows)}')
        for row in rows:
            print(f"{row['relname']}: RLS={row['relrowsecurity']}, backend_safe={row['backend_safe']}")
        if args.apply:
            count = protect_public_tables(connection)
            quote = connection.dialect.identifier_preparer.quote
            roles = connection.execute(text(
                "SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated')"
            )).scalars().all()
            for row in rows:
                table = 'public.' + quote(row['relname'])
                connection.execute(text(f'SELECT 1 FROM {table} LIMIT 1'))
                for role in roles:
                    # Roll back the role change and any permission error locally.
                    savepoint = connection.begin_nested()
                    try:
                        connection.execute(text(f'SET LOCAL ROLE {quote(role)}'))
                        try:
                            visible = connection.execute(text(f'SELECT 1 FROM {table} LIMIT 1')).first()
                            if visible is not None:
                                raise RuntimeError(f'{role} can still read {table}; refusing commit')
                        except DBAPIError as error:
                            if getattr(error.orig, 'pgcode', None) != '42501':
                                raise
                    finally:
                        savepoint.rollback()
            print(f'Protected {count} tables; backend reads and API role isolation verified; committing atomically.')
        else:
            print('Audit only. Use --apply to enable RLS and block Supabase API roles.')


if __name__ == '__main__':
    main()
