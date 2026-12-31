"""The only place that uses the job queue library, so that it can be replaced.

A module lists its jobs in `tasks.py`. A job may run more than once, for example after a crash,
so it calls a service that has the same result the second time. Pass record IDs, never secrets:
administrators can read the arguments.
"""

from functools import wraps

from django.dispatch import Signal
from procrastinate import RetryStrategy
from procrastinate.contrib.django import app
from procrastinate.contrib.django.models import ProcrastinateJob

SCANS = 'scans'
MAINTENANCE = 'maintenance'

# Sent with `name` and `job_id` when a job fails and will not be tried again.
job_failed = Signal()


def _announce_failure(run, context, worker):
    try:
        return run()
    except Exception as error:
        if context.task.get_retry_exception(error, context.job) is None:
            job_failed.send_robust(sender=None, name=context.job.task_name, job_id=context.job.id)
        raise


def job(queue, *, name=None, retry=None):
    """Make a function a job. Without a name it uses its import path."""
    return app.task(queue=queue, name=name, retry=retry or False, task_middleware=[_announce_failure])


def periodic(cron, *, name=None):
    """Run a function without arguments on a schedule, in UTC, once however many workers there are.

    Runs missed while no worker was active are skipped. A failed run is tried twice more.
    """

    def register(function):
        @wraps(function)
        def run(timestamp=None):  # the queue passes the planned time
            return function()

        task = job(MAINTENANCE, name=name, retry=RetryStrategy(max_attempts=3, wait=60))(run)
        return app.periodic(cron=cron)(task)

    return register


def start_named(queue, name, *, at=None, **arguments):
    """Like `start`, for a job whose code this process does not have. `at` is the earliest time to run it."""
    return app.configure_task(name, queue=queue, schedule_at=at).defer(**arguments)


def is_waiting(name, **arguments):
    """Whether a job with this name and these arguments has yet to start."""
    return ProcrastinateJob.objects.filter(task_name=name, status='todo', args__contains=arguments).exists()


def start(task, **arguments):
    """Queue a job in the current database transaction. A rollback removes it."""
    return task.defer(**arguments)
