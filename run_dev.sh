#!/bin/sh
# Convenience wrapper: runs the dev server against SQLite so it works
# without a MariaDB server present. Remove USE_SQLITE to use MariaDB.
export USE_SQLITE=1
exec "$(dirname "$0")/venv/bin/python" "$(dirname "$0")/manage.py" runserver 8000
