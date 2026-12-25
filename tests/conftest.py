"""Keep unit tests independent of local connection strings and model credentials."""

import os

import pytest

from mb_01_api.app.core.config import Settings, get_settings


@pytest.fixture(autouse=True)
def isolate_unit_settings(request, monkeypatch):
    if request.node.get_closest_marker("integration"):
        yield
        return
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name in Settings.model_fields:
        if name.upper() in os.environ:
            monkeypatch.delenv(name.upper())
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
