\set ON_ERROR_STOP on
\getenv compliance_password LIGHTHOUSE_COMPLIANCE_DB_PASSWORD
\getenv learning_password LIGHTHOUSE_LEARNING_DB_PASSWORD

SELECT 'CREATE DATABASE lighthouse' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'lighthouse')\gexec

\connect lighthouse

SELECT 'CREATE ROLE compliance_app LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'compliance_app')\gexec
SELECT 'CREATE ROLE learning_app LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'learning_app')\gexec

ALTER ROLE compliance_app WITH LOGIN PASSWORD :'compliance_password';
ALTER ROLE learning_app WITH LOGIN PASSWORD :'learning_password';

REVOKE ALL ON DATABASE lighthouse FROM PUBLIC;
GRANT CONNECT, TEMPORARY ON DATABASE lighthouse TO compliance_app, learning_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

CREATE SCHEMA IF NOT EXISTS compliance AUTHORIZATION compliance_app;
CREATE SCHEMA IF NOT EXISTS learning AUTHORIZATION learning_app;

ALTER ROLE compliance_app SET search_path = compliance;
ALTER ROLE learning_app SET search_path = learning;
