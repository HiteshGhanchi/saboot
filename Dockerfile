# The agent for a server without a graphics card: Deepgram listens, the voice and turn-taking models run on the processor.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HUB_DISABLE_TELEMETRY=1
WORKDIR /app
COPY pyproject.toml deploy/requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY deploy/get_models.py ./
RUN python get_models.py models
COPY saboot ./saboot
ENV SABOOT_MODELS=/app/models SABOOT_LISTENER=deepgram SABOOT_PUBLIC=1 SABOOT_THREADS=1 SABOOT_HOST=0.0.0.0 SABOOT_DATA=/tmp/saboot PORT=8080
RUN useradd --no-create-home app && python -c "import compileall; compileall.compile_dir('saboot', quiet=1)"
USER app
EXPOSE 8080
CMD ["python", "-m", "saboot"]
