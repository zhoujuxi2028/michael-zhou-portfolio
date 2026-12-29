-- V1 设计稿。每个连接都必须启用外键。仅用于新库。
PRAGMA foreign_keys = ON;
BEGIN;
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
  CHECK((status='running')=(finished_at IS NULL)),
  CHECK(status!='review' OR output_json IS NOT NULL),
  CHECK(status NOT IN ('failed','interrupted') OR error IS NOT NULL)
);
CREATE INDEX run_history ON runs(scenario,started_at DESC);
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
  PRIMARY KEY(run_id,version)
);
CREATE TABLE tasks (
  source_type TEXT NOT NULL,
  source_id TEXT NOT NULL,
  action_id TEXT NOT NULL,
  title TEXT NOT NULL,
  due_on TEXT,
  run_id TEXT NOT NULL REFERENCES runs(id),
  PRIMARY KEY(source_type,source_id,action_id)
);
-- parent_id 仅用于同场景重试。跨场景引用写入配置快照。
CREATE TRIGGER retry_guard BEFORE INSERT ON runs
WHEN NEW.parent_id IS NOT NULL AND NOT EXISTS (
  SELECT 1 FROM runs WHERE id=NEW.parent_id
    AND scenario=NEW.scenario AND status!='running'
)
BEGIN
  SELECT RAISE(ABORT,'invalid retry parent');
END;
CREATE TRIGGER run_update_guard BEFORE UPDATE ON runs
WHEN OLD.status!='running' OR NEW.status='running'
  OR NEW.id!=OLD.id OR NEW.request_key!=OLD.request_key
  OR NEW.parent_id IS NOT OLD.parent_id OR NEW.scenario!=OLD.scenario
  OR NEW.mode!=OLD.mode OR NEW.input_json!=OLD.input_json
  OR NEW.config_json!=OLD.config_json OR NEW.started_at!=OLD.started_at
BEGIN
  SELECT RAISE(ABORT,'invalid run transition');
END;
CREATE TRIGGER revision_guard BEFORE INSERT ON revisions
WHEN NOT EXISTS (SELECT 1 FROM runs WHERE id=NEW.run_id AND status='review')
  OR NEW.version!=(SELECT coalesce(max(version),0)+1 FROM revisions WHERE run_id=NEW.run_id)
  OR (NEW.decision='return' AND length(trim(NEW.note,char(9,10,13,32)))=0)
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
PRAGMA user_version = 1;
COMMIT;
