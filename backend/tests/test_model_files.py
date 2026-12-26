import pytest

from scripts import download_models as dm
from tests.conftest import needs_model


def test_a_changed_file_is_rejected(tmp_path, monkeypatch):
    src = tmp_path / "served.bin"
    src.write_bytes(b"not the model")
    dest = tmp_path / "tokenizer.json"
    with pytest.raises(dm.ChecksumError):
        dm.download(src.as_uri(), dest, dm.FILES["tokenizer.json"][1])
    assert list(tmp_path.iterdir()) == [src]  # nothing half-downloaded is left behind
    dm.download(src.as_uri(), dest, dm.file_sha256(src))
    assert dest.read_bytes() == b"not the model"


def test_revision_is_a_commit_not_a_branch():
    assert len(dm.REVISION) == 40 and f"/resolve/{dm.REVISION}/" in dm.BASE


@needs_model
def test_model_on_disk_is_the_one_the_settings_were_fitted_with():
    import json

    from app.config import get_settings
    s = get_settings()
    dm.verify(s.model_dir / dm.VISION, dm.VISION_SHA256)
    fitted = json.loads((s.artifacts_dir / "recognizer.json").read_text())["settings"]["vision_sha256"]
    assert dm.VISION_SHA256.startswith(fitted)
