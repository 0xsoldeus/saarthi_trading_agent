FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN pip install --no-cache-dir --only-binary=:all: "psycopg[binary]==3.2.13"
COPY thesis.py filings.py comparison.py replay.py memo.py riskbook.py council.py guard.py engine.py inputs.py desk.py launch.py evidence.py bot.py upstox_data.py desk.html ./
COPY cloud/worker.py cloud/__init__.py ./cloud/
USER 10001:10001
CMD ["python","-m","cloud.worker","serve"]
