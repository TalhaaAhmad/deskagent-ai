-- Run once on each computer, as the Postgres admin:
--   psql -U postgres -h 127.0.0.1 -f backend/setup.sql
-- This password is only for your own computer. Never use it online.

-- It may create databases, because the tests and the script that scores the AI make their own.
-- Set up before 26 December 2026? Then run once: ALTER ROLE deskagent CREATEDB;

CREATE ROLE deskagent LOGIN CREATEDB PASSWORD 'deskagent';
CREATE DATABASE deskagent OWNER deskagent;
CREATE DATABASE deskagent_test OWNER deskagent;
