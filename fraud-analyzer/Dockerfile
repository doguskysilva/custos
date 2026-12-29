FROM python:3.12-slim

# uv, copied from the official image
COPY --from=ghcr.io/astral-sh/uv:0.12.0 /uv /uvx /bin/

# Keep the virtualenv outside /app: docker-compose bind-mounts the service
# folder over /app, which would hide a .venv created inside it.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/opt/venv/bin:$PATH"

# Folder to Work
WORKDIR /app

# Dependencies, exactly as locked in uv.lock
COPY ./pyproject.toml ./uv.lock ./.python-version ./
RUN uv sync --locked --no-dev --no-install-project

COPY ./src ./src

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "80", "--reload"]
