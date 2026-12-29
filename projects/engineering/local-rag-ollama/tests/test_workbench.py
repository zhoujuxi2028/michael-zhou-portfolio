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
