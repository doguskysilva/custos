import pytest

from contract_testing import ProviderError, load_openapi


def test_missing_provider_folder_fails(tmp_path):
    with pytest.raises(ProviderError, match="does not exist"):
        load_openapi(tmp_path / "missing")


def test_provider_without_app_fails(tmp_path):
    # No pyproject or lock here, so the provider cannot be run.
    with pytest.raises(ProviderError):
        load_openapi(tmp_path)


def test_asyncapi_missing_provider_folder_fails(tmp_path):
    from contract_testing import load_asyncapi

    with pytest.raises(ProviderError, match="does not exist"):
        load_asyncapi(tmp_path / "missing")
