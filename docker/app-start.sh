#!/bin/sh
# Start script for the app container. Run as:  sed 's/\r$//' /app/docker/app-start.sh | sh
# (the sed strips Windows CRLF line endings so a checkout on Windows never breaks it).
set -e
cd /app

echo "==> Creating media and var folders"
mkdir -p "$MEDIA_ROOT/branding" "$MEDIA_ROOT/doctors" "$MEDIA_ROOT/kb" "$MEDIA_ROOT/evidence" \
         "$MEDIA_ROOT/documents" "$MEDIA_ROOT/capa" "$MEDIA_ROOT/imports" \
         "$STATIC_ROOT" "$LOG_DIR"

echo "==> Migrating database"
python manage.py migrate --noinput

echo "==> Collecting static files"
python manage.py collectstatic --noinput --verbosity 0

# Load the fictional demo hospital once, only when the database has no users yet.
# (seed_demo wipes the database, so it must never run on a database that already has data.)
case "$(echo "${SEED_DEMO_IF_EMPTY:-True}" | tr '[:upper:]' '[:lower:]')" in
  true|1|yes|on)
    if [ "$(python manage.py shell -c 'from django.contrib.auth import get_user_model as g; print(g().objects.count())')" = "0" ]; then
      echo "==> Empty database: loading demo data (about 30 seconds)"
      python manage.py seed_demo
    fi
    ;;
esac

case "$(echo "${DEBUG:-False}" | tr '[:upper:]' '[:lower:]')" in
  true|1|yes|on)
    echo "==> DEBUG is on: starting the Django dev server"
    exec python manage.py runserver 0.0.0.0:8000
    ;;
  *)
    echo "==> DEBUG is off: starting Gunicorn"
    exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers "${GUNICORN_WORKERS:-3}" \
         --timeout 60 --access-logfile - --error-logfile -
    ;;
esac
