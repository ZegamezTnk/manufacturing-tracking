#!/bin/sh
set -e

# Only the long-running server prepares the database; one-off commands
# such as `pytest` run as-is.
if [ "$1" = "python" ] && [ "$3" = "runserver" ]; then
  python manage.py migrate --noinput
  python manage.py seed_master_data
  python manage.py seed_demo_orders
  python manage.py ensure_admin
fi

exec "$@"
