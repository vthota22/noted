#!/bin/sh
cd /app
exec gunicorn --worker-tmp-dir /dev/shm --workers 2 --timeout 120 --bind 0.0.0.0:8080 app:app
