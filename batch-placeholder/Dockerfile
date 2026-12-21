FROM python:3.12-slim

ENV TZ=UTC \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY cli.py notifier.py repository.py runner.py ./

ENTRYPOINT ["python", "cli.py"]
