import pytest


@pytest.fixture(autouse=True)
def _integration(recorder_mock, enable_custom_integrations):
    """Real recorder, to check the statistics."""
