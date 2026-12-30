import os

import httpx
import pytest

# Sem isto, uma falha em checks.py apareceria só como "AssertionError", sem a diferença.
pytest.register_assert_rewrite("checks")

HELPDESK_URL = os.environ.get("HELPDESK_URL", "http://localhost:8000")

# Acima dos 30 s da borda: um corte precisa aparecer como 504, não como timeout do teste.
TIMEOUT_SECONDS = 60


@pytest.fixture(scope="session")
def helpdesk():
    with httpx.Client(base_url=HELPDESK_URL, timeout=TIMEOUT_SECONDS, trust_env=False) as client:
        yield client
