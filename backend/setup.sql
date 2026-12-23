-- Run once on each computer, as the Postgres admin:
--   psql -U postgres -h 127.0.0.1 -f backend/setup.sql
-- This password is only for your own computer. Never use it online.

CREATE ROLE deskagent LOGIN PASSWORD 'deskagent';
CREATE DATABASE deskagent OWNER deskagent;
CREATE DATABASE deskagent_test OWNER deskagent;
