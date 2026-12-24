#!/bin/sh
set -eu
python manage.py migrate --noinput
if [ "${KAZY_SEED_DEMO:-0}" = "1" ]; then
    python manage.py seed_demo_if_empty
fi
exec python manage.py runserver 0.0.0.0:8000 --noreload
