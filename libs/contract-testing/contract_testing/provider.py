"""Load a provider service's OpenAPI or AsyncAPI document by running its code."""

import json
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

# Variables from the caller's venv must not leak into the provider's uv run.
LEAKED_VARIABLES = {"VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "UV_PROJECT_ENVIRONMENT"}
OPENAPI_CODE = "import json; from src.main import app; print(json.dumps(app.openapi()))"
ASYNCAPI_CODE = (
    "import json; from src.main import app; "
    "print(json.dumps(app.schema.to_specification().to_jsonable()))"
)


class ProviderError(RuntimeError):
    """The provider's document could not be generated."""


@lru_cache(maxsize=None)
def _generate(provider_dir: Path, code: str) -> dict:
    if not provider_dir.is_dir():
        raise ProviderError(f"provider folder {provider_dir} does not exist")

    uv = shutil.which("uv")
    if uv is None:
        raise ProviderError("uv is needed to generate the provider's document")

    env = {k: v for k, v in os.environ.items() if k not in LEAKED_VARIABLES}
    result = subprocess.run(
        [uv, "run", "--locked", "python", "-c", code],
        cwd=provider_dir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise ProviderError(
            f"could not generate the document of {provider_dir}:\n{result.stderr}"
        )
    return json.loads(result.stdout)


def load_openapi(provider_dir: Path) -> dict:
    """The OpenAPI document of the app at src.main:app in provider_dir."""
    return _generate(Path(provider_dir).resolve(), OPENAPI_CODE)


def load_asyncapi(provider_dir: Path) -> dict:
    """The AsyncAPI document of the app at src.main:app in provider_dir."""
    return _generate(Path(provider_dir).resolve(), ASYNCAPI_CODE)
