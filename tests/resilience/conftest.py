import os

import pytest
from scenario import Helpdesk, Provider


@pytest.fixture(scope="session")
def helpdesk():
    return Helpdesk(os.environ["HELPDESK_URL"])


@pytest.fixture(autouse=True)
def provider():
    """Cada cenário começa e termina com o provider em modo normal, mesmo quando o teste falha."""
    provider = Provider(os.environ["PROVIDER_URL"])
    provider.reset()
    yield provider
    provider.settle()
