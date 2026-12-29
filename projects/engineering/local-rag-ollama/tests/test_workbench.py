import pytest
from streamlit.testing.v1 import AppTest

from lab.catalog import TITLES
from rag.config import ROOT


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception


@pytest.mark.parametrize("title", TITLES.values())
def test_page(title, tmp_path, monkeypatch):
    monkeypatch.setenv("LAB_HOME", str(tmp_path))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
    click(app, title)
    click(app, "执行任务")
    assert app.get("download_button")
    click(app, "保存复核")
    click(app, "修改并重试")
    click(app, "执行任务")
    assert app.get("download_button")


def test_edit_input_and_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("LAB_HOME", str(tmp_path))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
    click(app, "人力行政财务")
    next(x for x in app.text_area if x.label == "逐夜金额").input("600,501")
    click(app, "执行任务")
    assert any("超额 101.00" in t.value for t in app.text)
    assert any("执行历史 · 1" in b.label for b in app.button)
    restarted = AppTest.from_file(str(ROOT / "app.py"), default_timeout=15).run()
    assert any("执行历史 · 1" in b.label for b in restarted.button)
    click(restarted, "执行历史 · 1")
    assert any("人力行政财务" in m.value and "可复核" in m.value for m in restarted.markdown)
