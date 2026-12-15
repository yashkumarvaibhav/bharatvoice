-- SIMULATED bank owner. Only the db and app containers share this Unix socket.
CREATE ROLE demo LOGIN;
CREATE DATABASE demo OWNER demo;
\connect demo
CREATE EXTENSION IF NOT EXISTS vector;
