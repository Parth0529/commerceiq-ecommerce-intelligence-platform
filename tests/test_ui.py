"""Exercise actual Streamlit pages, including a narrow selection."""

from streamlit.testing.v1 import AppTest

from commerceiq import ROOT


def test_pages(monkeypatch):
    monkeypatch.setenv("COMMERCEIQ_OFFLINE", "1")
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=100).run()
    assert not app.exception and not app.error
    assert app.metric[1].value == "89,860"
    for name in app.sidebar.radio[0].options[1:]:
        app.sidebar.radio[0].set_value(name).run()
        assert not app.exception and not app.error, name
        assert app.title[0].value == name
    app.sidebar.radio[0].set_value("Executive overview").run()
    app.selectbox[0].select("North").run()
    assert not app.exception and app.metric[1].value != "89,860"
