FROM python:3.12-slim

ENV TZ=UTC \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY cli.py .

ENTRYPOINT ["python", "cli.py"]
