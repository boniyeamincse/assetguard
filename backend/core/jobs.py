"""The only place that uses the job queue library, so that it can be replaced.

A module lists its jobs in `tasks.py`. A job may run more than once, for example after a crash,
so it calls a service that has the same result the second time. Pass record IDs, never secrets:
administrators can read the arguments.
"""

from functools import wraps

from procrastinate import RetryStrategy
from procrastinate.contrib.django import app

SCANS = 'scans'
MAINTENANCE = 'maintenance'


def job(queue, *, name=None):
    """Make a function a job. Without a name it uses its import path."""
    return app.task(queue=queue, name=name)


def periodic(cron, *, name=None):
    """Run a function without arguments on a schedule, in UTC, once however many workers there are.

    Runs missed while no worker was active are skipped. A failed run is tried twice more.
    """

    def register(function):
        @wraps(function)
        def run(timestamp=None):  # the queue passes the planned time
            return function()

        task = app.task(queue=MAINTENANCE, name=name, retry=RetryStrategy(max_attempts=3, wait=60))(run)
        return app.periodic(cron=cron)(task)

    return register


def start(task, **arguments):
    """Queue a job in the current database transaction. A rollback removes it."""
    return task.defer(**arguments)
