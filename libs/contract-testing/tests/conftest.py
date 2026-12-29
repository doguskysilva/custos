from copy import deepcopy

import pytest
from sample import CONSUMER_RESPONSE, SAMPLE_DOCUMENT


@pytest.fixture
def document() -> dict:
    """A fresh copy of the sample document, safe to mutate."""
    return deepcopy(SAMPLE_DOCUMENT)


@pytest.fixture
def consumer_response() -> dict:
    return deepcopy(CONSUMER_RESPONSE)
