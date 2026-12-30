-- V3 记忆表加法契约。纯 DDL：不含 BEGIN/COMMIT/PRAGMA，由 Store 在单事务内逐条执行。
CREATE TABLE memories (
  id TEXT PRIMARY KEY NOT NULL,
  owner_id TEXT NOT NULL REFERENCES users(id),
  run_id TEXT NOT NULL REFERENCES runs(id),
  fact_key TEXT NOT NULL CHECK(length(trim(fact_key)) BETWEEN 1 AND 64),
  fact_value_json TEXT NOT NULL CHECK(json_valid(fact_value_json)),
  source_snapshot_json TEXT NOT NULL CHECK(json_valid(source_snapshot_json)),
  source_hash TEXT NOT NULL CHECK(length(source_hash)=64),
  confirmed_by TEXT NOT NULL REFERENCES users(id),
  confirmed_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active'
    CHECK(status IN ('active','revoked','expired')),
  expires_at TEXT,
  revoked_at TEXT,
  revoked_by TEXT REFERENCES users(id),
  CHECK((status='revoked')=(revoked_at IS NOT NULL)),
  CHECK(status!='revoked' OR revoked_by IS NOT NULL),
  CHECK(status='revoked' OR (revoked_at IS NULL AND revoked_by IS NULL)),
  CHECK(status!='expired' OR expires_at IS NOT NULL)
);
CREATE UNIQUE INDEX memory_active_identity
  ON memories(owner_id,run_id,fact_key) WHERE status='active';
CREATE INDEX memory_owner_status ON memories(owner_id,status,confirmed_at DESC);
CREATE TRIGGER memory_owner_guard BEFORE INSERT ON memories
WHEN NOT EXISTS (
  SELECT 1 FROM runs WHERE id=NEW.run_id AND owner_id=NEW.owner_id
    AND owner_id IS NOT NULL AND scenario='quality' AND status='review'
)
BEGIN
  SELECT RAISE(ABORT,'memory owner mismatch');
END;
CREATE TRIGGER memory_update_guard BEFORE UPDATE ON memories
WHEN OLD.status!='active'
  OR NEW.status NOT IN ('revoked','expired')
  OR NEW.id!=OLD.id
  OR NEW.owner_id IS NOT OLD.owner_id
  OR NEW.run_id!=OLD.run_id
  OR NEW.fact_key!=OLD.fact_key
  OR NEW.fact_value_json!=OLD.fact_value_json
  OR NEW.source_snapshot_json!=OLD.source_snapshot_json
  OR NEW.source_hash!=OLD.source_hash
  OR NEW.confirmed_by IS NOT OLD.confirmed_by
  OR NEW.confirmed_at!=OLD.confirmed_at
  OR (NEW.expires_at IS NOT OLD.expires_at AND NOT (
       NEW.status='expired' AND OLD.expires_at IS NULL AND NEW.expires_at IS NOT NULL))
  OR (NEW.revoked_at IS NOT OLD.revoked_at AND NOT NEW.status='revoked')
  OR (NEW.revoked_by IS NOT OLD.revoked_by AND NOT NEW.status='revoked')
  OR (NEW.status='revoked' AND (NEW.revoked_at IS NULL OR NEW.revoked_by IS NULL))
  OR (NEW.status='expired' AND NEW.expires_at IS NULL)
  OR (NEW.status='expired' AND (NEW.revoked_at IS NOT NULL OR NEW.revoked_by IS NOT NULL))
BEGIN
  SELECT RAISE(ABORT,'invalid memory transition');
END;
CREATE TRIGGER memory_no_delete BEFORE DELETE ON memories
BEGIN
  SELECT RAISE(ABORT,'memories are append/invalidate only');
END;
