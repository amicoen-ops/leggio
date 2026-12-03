"""Fixture condivise dei test."""
import pytest


def pytest_collection_modifyitems(config, items):
    """I test e2e (browser vero) girano solo se chiesti con `-m e2e`."""
    if "e2e" in (config.getoption("-m") or ""):
        return
    salta = pytest.mark.skip(reason="prova nel browser: si avvia con -m e2e")
    for item in items:
        if "e2e" in item.keywords:
            item.add_marker(salta)
