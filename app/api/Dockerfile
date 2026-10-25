FROM python:3.12-alpine3.24

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ACCOUNTS_DB=/data/accounts.db

WORKDIR /app

COPY api/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY api/main.py api/db.py api/security.py api/limits.py api/admin.py ./

# /data holds the SQLite file; a new volume takes over this owner
RUN addgroup -S app && adduser -S -H -G app app && mkdir -p /data && chown app:app /data

USER app

EXPOSE 3000

# one process: the attempt limits live in memory; no access log (no IP addresses on disk)
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "3000", "--workers", "1", "--no-server-header", "--no-access-log"]
