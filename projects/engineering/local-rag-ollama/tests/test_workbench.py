import pytest
from streamlit.testing.v1 import AppTest

from lab import auth
from lab.catalog import TITLES
from lab.store import Store
from rag.config import ROOT

PASSWORD = "Passw0rd!2026"


def seed_admin(tmp_path):
    store = Store(tmp_path / "runs.sqlite3")
    auth.bootstrap_admin(store.path, "admin", PASSWORD)
    return store.path


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception


def login(app, username="admin", password=PASSWORD):
    app.text_input(key="login_username").input(username)
    app.text_input(key="login_password").input(password)
    click(app, "登录")


@pytest.mark.parametrize("title", TITLES.values())
def test_page(title, tmp_path, monkeypatch):
    monkeypatch.setenv("LAB_HOME", str(tmp_path))
    monkeypatch.setenv("RAG_DB_DIR", str(tmp_path / "chroma"))
    seed_admin(tmp_path)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
    login(app)
    click(app, title)
    click(app, "执行任务")
    assert app.get("download_button")
    click(app, "保存复核")
    click(app, "修改并重试")
    click(app, "执行任务")
    assert app.get("download_button")


def test_edit_input_and_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("LAB_HOME", str(tmp_path))
    monkeypatch.setenv("RAG_DB_DIR", str(tmp_path / "chroma"))
    seed_admin(tmp_path)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
    login(app)
    click(app, "人力行政财务")
    next(x for x in app.text_area if x.label == "逐夜金额").input("600,501")
    click(app, "执行任务")
    assert any("超额 101.00" in t.value for t in app.text)
    assert any("执行历史 · 1" in b.label for b in app.button)
    restarted = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
    assert any(b.label == "登录" for b in restarted.button)
    login(restarted)
    assert any("执行历史 · 1" in b.label for b in restarted.button)
    click(restarted, "执行历史 · 1")
    assert any("人力行政财务" in m.value and "可复核" in m.value for m in restarted.markdown)
