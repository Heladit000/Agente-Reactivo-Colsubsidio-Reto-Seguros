-- Create lmg role if it doesn't exist, then create colsubsidio database.
-- Peer auth uses your Linux user — no password needed after this.
-- Run ONCE:  sudo -u postgres psql -f scripts/setup-db.sql

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'lmg') THEN
        CREATE ROLE lmg WITH LOGIN SUPERUSER CREATEDB CREATEROLE;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'david') THEN
        CREATE ROLE david WITH LOGIN PASSWORD 'david_secreto';
    ELSE
        ALTER ROLE david WITH LOGIN PASSWORD 'david_secreto';
    END IF;
END
$$;

SELECT 'CREATE DATABASE colsubsidio OWNER lmg'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'colsubsidio')\gexec

GRANT ALL PRIVILEGES ON DATABASE colsubsidio TO david;
