#!/bin/sh
# Back up client uploads (MEDIA_DIR) and the database. Run from anywhere:
#   sh deploy/backup.sh
# Backups go to <project>/backups/ (or BACKUP_DIR from .env); the newest KEEP_DAYS days are kept.
set -e
cd "$(dirname "$0")/.."

# Read only the values this script needs from .env.
env_value() { grep -E "^$1=" .env | tail -n 1 | cut -d= -f2- | sed 's/\r$//'; }
MEDIA_DIR="$(env_value MEDIA_DIR)"; MEDIA_DIR="${MEDIA_DIR:-./media}"
DATABASE_URL="$(env_value DATABASE_URL)"
CONTAINER_NAME="$(env_value CONTAINER_NAME)"
BACKUP_DIR="$(env_value BACKUP_DIR)"; BACKUP_DIR="${BACKUP_DIR:-./backups}"
KEEP_DAYS="$(env_value BACKUP_KEEP_DAYS)"; KEEP_DAYS="${KEEP_DAYS:-14}"

STAMP="$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR" ./backups

echo "Backing up media from $MEDIA_DIR"
tar -czf "$BACKUP_DIR/media-$STAMP.tar.gz" -C "$MEDIA_DIR" .

if [ -z "$DATABASE_URL" ]; then
  echo "Backing up SQLite database"
  # Consistent copy even while the app is running (Python's sqlite3 backup API, inside the container).
  docker exec "$CONTAINER_NAME" python -c "import sqlite3; s=sqlite3.connect('/app/db.sqlite3'); d=sqlite3.connect('/app/backups/.db-tmp.sqlite3'); s.backup(d); d.close()" 2>/dev/null \
    && mv ./backups/.db-tmp.sqlite3 "$BACKUP_DIR/db-$STAMP.sqlite3" \
    || cp db.sqlite3 "$BACKUP_DIR/db-$STAMP.sqlite3"
  gzip "$BACKUP_DIR/db-$STAMP.sqlite3"
else
  echo "Backing up database from DATABASE_URL"
  pg_dump "$DATABASE_URL" | gzip > "$BACKUP_DIR/db-$STAMP.sql.gz"
fi

find "$BACKUP_DIR" -maxdepth 1 -type f \( -name 'media-*' -o -name 'db-*' \) -mtime +"$KEEP_DAYS" -delete
echo "Backup done: $BACKUP_DIR"
