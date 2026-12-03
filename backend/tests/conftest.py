import pytest


@pytest.fixture(autouse=True)
def _no_shared_answers(tmp_path_factory, monkeypatch):
    """Recognition answers of a test never reach data/ or another test."""
    from backend import answers
    monkeypatch.setattr(answers, "PATH", tmp_path_factory.mktemp("answers") / "recognition.db")
    monkeypatch.setattr(answers, "_failed_at", None)


@pytest.fixture(autouse=True)
def _no_model_lookup(monkeypatch):
    """Tests never ask a real SwarmUI for model architectures: unknown, so
    every LoRA and sheet is sent as before (tests that need them set them)."""
    from backend import model_compat
    monkeypatch.setattr(model_compat, "_fetch", _empty_architectures)
    model_compat.clear_cache()


async def _empty_architectures():
    return {}, {}
