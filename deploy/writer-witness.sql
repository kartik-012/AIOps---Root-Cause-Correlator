-- A dedicated non-owner login. No application rows or credentials are copied here.
CREATE SCHEMA writer_guard;
REVOKE ALL ON SCHEMA writer_guard FROM PUBLIC;
CREATE TABLE writer_guard.witness (
    singleton boolean PRIMARY KEY CHECK (singleton),
    epoch bigint NOT NULL CHECK (epoch >= 0),
    generation uuid
);
INSERT INTO writer_guard.witness VALUES (true,0,NULL);
GRANT USAGE ON SCHEMA writer_guard TO aiops_witness;
GRANT SELECT, UPDATE(epoch,generation) ON writer_guard.witness TO aiops_witness;
