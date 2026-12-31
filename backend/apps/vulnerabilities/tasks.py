from apps.settings.services import site_time
from apps.vulnerabilities.services.workflow import auto_close_due, remind_auto_close, reopen_expired_risks
from core.jobs import periodic


@periodic('0 * * * *')
def remind_before_auto_close():
    with site_time():
        remind_auto_close()


@periodic('5 * * * *')
def close_and_reopen():
    with site_time():
        auto_close_due()
        reopen_expired_risks()
