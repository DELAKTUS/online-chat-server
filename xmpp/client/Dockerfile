FROM python:3.13-slim-trixie
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY chat_xmpp ./chat_xmpp
ENV PATH="/app/.venv/bin:$PATH"
CMD ["python", "-m", "chat_xmpp.smoke"]
