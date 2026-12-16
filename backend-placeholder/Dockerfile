FROM python:3.12-slim

ENV TZ=UTC \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY server.py .

EXPOSE 8080

CMD ["python", "server.py"]
