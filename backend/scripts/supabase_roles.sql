-- Run once in the Supabase SQL Editor using the project owner (`postgres`) role
-- BEFORE starting FastAPI in production so runtime CRUD uses a least-privilege role.
-- Replace `REPLACE_WITH_STRONG_RUNTIME_PASSWORD` with a generated secret before executing.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'vael_app_runtime') THEN
        CREATE ROLE vael_app_runtime
            LOGIN
            PASSWORD 'REPLACE_WITH_STRONG_RUNTIME_PASSWORD'
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOINHERIT;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO vael_app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO vael_app_runtime;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO vael_app_runtime;

-- Ensure future Alembic migrations executed as `postgres` automatically grant CRUD to `vael_app_runtime`.
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO vael_app_runtime;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO vael_app_runtime;
