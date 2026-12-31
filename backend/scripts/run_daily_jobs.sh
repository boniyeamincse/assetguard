#!/bin/sh
# Daily maintenance: run once a day from cron or a similar scheduler.
set -e
cd "$(dirname "$0")/.."
python manage.py send_auto_close_reminders
python manage.py auto_close_bugs
