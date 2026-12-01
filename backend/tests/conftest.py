import pytest


@pytest.fixture(autouse=True)
def _no_shared_answers(tmp_path_factory, monkeypatch):
    """Recognition answers of a test never reach data/ or another test."""
    from backend import answers
    monkeypatch.setattr(answers, "PATH", tmp_path_factory.mktemp("answers") / "recognition.db")
    monkeypatch.setattr(answers, "_failed_at", None)
