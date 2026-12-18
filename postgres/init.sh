#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username postgres --dbname ztrv <<'SQL'
\getenv app_password POSTGRES_APP_PASSWORD
SELECT format('CREATE ROLE ztrv_registry LOGIN PASSWORD %L', :'app_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'ztrv_registry') \gexec
CREATE TABLE IF NOT EXISTS public.nonce_registry (
    nonce text PRIMARY KEY,
    expires_at timestamptz NOT NULL
);
CREATE EXTENSION IF NOT EXISTS pg_ttl_index;
SELECT ttl_create_index('public.nonce_registry', 'expires_at', 0);
CREATE OR REPLACE FUNCTION public.registry_start_cleanup() RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_catalog
AS $$ SELECT public.ttl_start_worker() $$;
REVOKE ALL ON FUNCTION public.registry_start_cleanup() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.registry_start_cleanup() TO ztrv_registry;
GRANT CONNECT ON DATABASE ztrv TO ztrv_registry;
GRANT USAGE ON SCHEMA public TO ztrv_registry;
GRANT INSERT, SELECT ON public.nonce_registry TO ztrv_registry;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON FUNCTION public.ttl_start_worker() FROM PUBLIC;
REVOKE ALL ON FUNCTION public.ttl_stop_worker() FROM PUBLIC;
REVOKE ALL ON FUNCTION public.ttl_runner() FROM PUBLIC;
SQL
