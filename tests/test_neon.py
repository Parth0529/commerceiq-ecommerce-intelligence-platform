from io import BytesIO

import pytest

from commerceiq import storage
from commerceiq.cloud import validate
from commerceiq.settings import Storage, read_settings


def test_offline_and_local_are_isolated(tmp_path):
    (tmp_path / ".env.local").write_text("DATABASE_URL=example\nAWS_ENDPOINT_URL_S3=x")
    assert not read_settings(tmp_path, {"COMMERCEIQ_OFFLINE": "1"}).database
    local = read_settings(tmp_path, {"COMMERCEIQ_DATABASE_URL": "local"})
    assert local.database == "local" and not local.storage
    with pytest.raises(ValueError):
        validate(local)
    with pytest.raises(ValueError):
        read_settings(tmp_path, {})


def test_bundle_priority(tmp_path):
    (tmp_path / ".env").write_text("DATABASE_URL=first")
    (tmp_path / ".env.local").write_text("DATABASE_URL=second")
    assert read_settings(tmp_path, {}).database == "first"
    assert read_settings(tmp_path, {"DATABASE_URL": "third"}).database == "third"


def test_storage_privacy():
    s = Storage("http://example.com", "region", "key", "secret-value")
    assert "secret-value" not in repr(s)
    with pytest.raises(ValueError):
        s.check()


def test_corruption_stops_download(monkeypatch):
    stream = BytesIO(b"incomplete")

    class Client:
        def get_object(self, **kwargs):
            assert kwargs["Bucket"] == "uploads"
            return {"Body": stream}

        def close(self):
            pass

    monkeypatch.setattr(storage, "storage_client", lambda s: Client())
    with pytest.raises(ValueError, match="differs"):
        storage.read_report(None)
    assert stream.closed
