"""独立验证 V1 数据库设计，所有文件仅存在于临时目录。"""
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


class StorageDesign(unittest.TestCase):
    def connect(self):
        db = sqlite3.connect(self.path, timeout=0.1, isolation_level=None)
        self.addCleanup(db.close)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.db"
        self.db = self.connect()
        self.db.executescript(Path(__file__).with_name("v1-storage.sql").read_text())
        self.start("a")

    def start(self, key, scenario="qa", parent=None, request=None):
        self.db.execute("""INSERT INTO runs
            (id,request_key,scenario,parent_id,mode,input_json,config_json)
            VALUES(?,?,?,?,'rules','{}','{}')""", (key, request or key, scenario, parent))

    def finish(self):
        self.db.execute("""UPDATE runs SET status='review',output_json='{}',
            finished_at=CURRENT_TIMESTAMP WHERE id='a'""")

    def test_retries(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.start("b", parent="a")
        self.finish()
        with self.assertRaises(sqlite3.IntegrityError):
            self.start("b", "sales", "a")
        self.start("b", parent="a")
        with self.assertRaises(sqlite3.IntegrityError):
            self.start("c", request="b")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE runs SET output_json='[]' WHERE id='a'")

    def test_review(self):
        insert = "INSERT INTO revisions VALUES('a',?,'return','draft',?,CURRENT_TIMESTAMP)"
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(insert, (1, "待补证据"))
        self.finish()
        for bad in [(1, " \t"), (2, "跳号")]:
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute(insert, bad)
        self.db.execute(insert, (1, "待补证据"))
        self.db.execute(insert, (2, "缺少日期"))
        for sql in ["DELETE FROM revisions", "UPDATE revisions SET note=''"]:
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute(sql)

    def test_reopen_rollback_and_recovery(self):
        self.db.execute("INSERT INTO steps VALUES('a',1,'parse','{}','{}',2)")
        self.db.execute("BEGIN IMMEDIATE")
        self.finish()
        self.db.execute("INSERT INTO tasks VALUES('ticket','T17','1','跟进',NULL,'a')")
        self.db.close()
        db = self.connect()
        self.assertEqual(db.execute("SELECT count(*) FROM tasks").fetchone(), (0,))
        self.assertEqual(db.execute("SELECT count(*) FROM steps").fetchone(), (1,))
        self.assertEqual(db.execute("""UPDATE runs SET status='interrupted',
            error='restart',finished_at=CURRENT_TIMESTAMP WHERE status='running'""").rowcount, 1)
        self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))

    def test_second_writer(self):
        other = self.connect()
        self.db.execute("BEGIN IMMEDIATE")
        with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
            other.execute("BEGIN IMMEDIATE")
        self.db.execute("ROLLBACK")
        other.execute("BEGIN IMMEDIATE")
        other.execute("ROLLBACK")


if __name__ == "__main__":
    unittest.main()
