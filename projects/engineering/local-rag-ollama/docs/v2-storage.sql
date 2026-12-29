-- V1.1 多用户与审计（V2）新库完整契约。仅用于新库；连接层仍需设置 PRAGMA。
PRAGMA foreign_keys = ON;
PRAGMA recursive_triggers = ON;
BEGIN;

CREATE TABLE users (
  id TEXT PRIMARY KEY NOT NULL,
  username TEXT NOT NULL COLLATE NOCASE UNIQUE
    CHECK(length(trim(username)) BETWEEN 1 AND 32),
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('operator','reviewer','admin')),
  active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
  failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK(failed_attempts>=0),
  locked_until TEXT,
  session_version INTEGER NOT NULL DEFAULT 1 CHECK(session_version>0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE runs (
  id TEXT PRIMARY KEY NOT NULL,
  request_key TEXT NOT NULL UNIQUE,
  parent_id TEXT REFERENCES runs(id),
  scenario TEXT NOT NULL CHECK(scenario IN
    ('knowledge','qa','sales','support','meeting','analytics','expense','quality','personal')),
  mode TEXT NOT NULL CHECK(mode IN ('rules','local_model')),
  input_json TEXT NOT NULL CHECK(json_valid(input_json)),
  config_json TEXT NOT NULL CHECK(json_valid(config_json)),
  started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  finished_at TEXT,
  status TEXT NOT NULL DEFAULT 'running'
    CHECK(status IN ('running','review','needs_input','failed','interrupted')),
  output_json TEXT CHECK(json_valid(output_json) OR output_json IS NULL),
  error TEXT,
  owner_id TEXT REFERENCES users(id),
  CHECK((status='running')=(finished_at IS NULL)),
  CHECK(status!='review' OR output_json IS NOT NULL),
  CHECK(status NOT IN ('failed','interrupted') OR error IS NOT NULL)
);
CREATE INDEX run_history ON runs(owner_id, scenario, started_at DESC);
CREATE INDEX run_owner_time ON runs(owner_id, started_at DESC);

CREATE TABLE steps (
  run_id TEXT NOT NULL REFERENCES runs(id),
  seq INTEGER NOT NULL CHECK(seq>0),
  tool TEXT NOT NULL,
  args_json TEXT NOT NULL CHECK(json_valid(args_json)),
  result_json TEXT NOT NULL CHECK(json_valid(result_json)),
  elapsed_ms INTEGER NOT NULL CHECK(elapsed_ms>=0),
  PRIMARY KEY(run_id,seq)
);

CREATE TABLE revisions (
  run_id TEXT NOT NULL REFERENCES runs(id),
  version INTEGER NOT NULL CHECK(version>0),
  decision TEXT NOT NULL CHECK(decision IN ('edit','accept','return')),
  draft TEXT NOT NULL,
  note TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  actor_id TEXT REFERENCES users(id),
  PRIMARY KEY(run_id,version)
);

CREATE TABLE tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  owner_id TEXT REFERENCES users(id),
  source_type TEXT NOT NULL,
  source_id TEXT NOT NULL,
  action_id TEXT NOT NULL,
  title TEXT NOT NULL,
  due_on TEXT,
  run_id TEXT NOT NULL REFERENCES runs(id)
);
CREATE UNIQUE INDEX task_identity
  ON tasks(ifnull(owner_id,'~legacy'), source_type, source_id, action_id);
CREATE INDEX task_owner_due ON tasks(owner_id, due_on);

CREATE TABLE audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  actor_id TEXT REFERENCES users(id),
  actor_name TEXT NOT NULL,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id TEXT,
  outcome TEXT NOT NULL CHECK(outcome IN ('allow','deny')),
  detail_json TEXT NOT NULL CHECK(json_valid(detail_json)),
  prev_hash TEXT NOT NULL CHECK(length(prev_hash)=64),
  entry_hash TEXT NOT NULL CHECK(length(entry_hash)=64)
);
CREATE INDEX audit_actor_time ON audit_log(actor_id, id DESC);
CREATE INDEX audit_action_time ON audit_log(action, id DESC);

-- parent_id 仅用于同场景重试；parent 归属/可见性由 Store 校验。
CREATE TRIGGER retry_guard BEFORE INSERT ON runs
WHEN NEW.parent_id IS NOT NULL AND NOT EXISTS (
  SELECT 1 FROM runs WHERE id=NEW.parent_id
    AND scenario=NEW.scenario AND status!='running'
)
BEGIN
  SELECT RAISE(ABORT,'invalid retry parent');
END;

CREATE TRIGGER run_owner_guard BEFORE INSERT ON runs
WHEN NEW.owner_id IS NULL
BEGIN
  SELECT RAISE(ABORT,'run owner required');
END;

CREATE TRIGGER run_update_guard BEFORE UPDATE ON runs
WHEN OLD.status!='running' OR NEW.status='running'
  OR NEW.id!=OLD.id OR NEW.request_key!=OLD.request_key
  OR NEW.parent_id IS NOT OLD.parent_id OR NEW.scenario!=OLD.scenario
  OR NEW.mode!=OLD.mode OR NEW.input_json!=OLD.input_json
  OR NEW.config_json!=OLD.config_json OR NEW.started_at!=OLD.started_at
  OR NEW.owner_id IS NOT OLD.owner_id
BEGIN
  SELECT RAISE(ABORT,'invalid run transition');
END;

CREATE TRIGGER task_owner_guard BEFORE INSERT ON tasks
WHEN NEW.owner_id IS NULL OR NOT EXISTS (
  SELECT 1 FROM runs WHERE id=NEW.run_id AND owner_id=NEW.owner_id
)
BEGIN
  SELECT RAISE(ABORT,'task owner mismatch');
END;

CREATE TRIGGER revision_guard BEFORE INSERT ON revisions
WHEN NOT EXISTS (SELECT 1 FROM runs WHERE id=NEW.run_id AND status='review')
  OR NEW.version!=(SELECT coalesce(max(version),0)+1 FROM revisions WHERE run_id=NEW.run_id)
  OR (NEW.decision='return' AND length(trim(NEW.note,char(9,10,13,32)))=0)
  OR NEW.actor_id IS NULL
BEGIN
  SELECT RAISE(ABORT,'invalid review');
END;

CREATE TRIGGER revision_no_update BEFORE UPDATE ON revisions
BEGIN
  SELECT RAISE(ABORT,'append revisions only');
END;

CREATE TRIGGER revision_no_delete BEFORE DELETE ON revisions
BEGIN
  SELECT RAISE(ABORT,'append revisions only');
END;

CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_log
BEGIN
  SELECT RAISE(ABORT,'audit log is append-only');
END;

CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_log
BEGIN
  SELECT RAISE(ABORT,'audit log is append-only');
END;

PRAGMA user_version = 2;
COMMIT;
