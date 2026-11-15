#!/bin/bash
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    CREATE EXTENSION IF NOT EXISTS vector;
    SELECT 'CREATE DATABASE acms_test'
    WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'acms_test')\gexec
EOSQL

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "acms_test" <<-EOSQL
    CREATE EXTENSION IF NOT EXISTS vector;
EOSQL
