"""Load a provider service's OpenAPI document by running its own code."""

import json
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

# Variables from the caller's venv must not leak into the provider's uv run.
LEAKED_VARIABLES = {"VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME", "UV_PROJECT_ENVIRONMENT"}
GENERATE = "import json; from src.main import app; print(json.dumps(app.openapi()))"


class ProviderError(RuntimeError):
    """The provider's OpenAPI document could not be generated."""


@lru_cache(maxsize=None)
def load_openapi(provider_dir: Path) -> dict:
    """Return the OpenAPI document of the app at src.main:app in provider_dir."""
    provider_dir = Path(provider_dir).resolve()
    if not provider_dir.is_dir():
        raise ProviderError(f"provider folder {provider_dir} does not exist")

    uv = shutil.which("uv")
    if uv is None:
        raise ProviderError("uv is needed to generate the provider's OpenAPI document")

    env = {k: v for k, v in os.environ.items() if k not in LEAKED_VARIABLES}
    result = subprocess.run(
        [uv, "run", "--locked", "python", "-c", GENERATE],
        cwd=provider_dir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise ProviderError(
            f"could not generate the OpenAPI document of {provider_dir}:\n"
            f"{result.stderr}"
        )
    return json.loads(result.stdout)
