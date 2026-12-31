# Statuses that count as open work in statistics, risk scores and reports.
OPEN_STATUSES = ('new', 'triaged', 'assigned', 'in_progress', 'fixed', 'ready_for_retest', 'retesting', 'reopened')

# Product rules, section 2. A missing edge is always forbidden.
NEXT_STATUS = {
    'new': ('triaged', 'assigned', 'rejected', 'risk_accepted'),
    'triaged': ('assigned', 'rejected', 'risk_accepted'),
    'assigned': ('in_progress', 'triaged', 'rejected', 'risk_accepted'),
    'in_progress': ('assigned', 'fixed', 'rejected', 'risk_accepted'),
    'fixed': ('ready_for_retest', 'in_progress', 'waiting_for_auto_close'),
    'ready_for_retest': ('retesting', 'in_progress'),
    'retesting': ('verified_fixed', 'reopened', 'ready_for_retest'),
    'verified_fixed': ('closed', 'reopened'),
    'waiting_for_auto_close': ('auto_closed', 'reopened'),
    'reopened': ('assigned', 'in_progress', 'rejected', 'risk_accepted'),
    'closed': ('reopened',),
    'auto_closed': ('reopened',),
    'rejected': ('reopened',),
    'risk_accepted': ('reopened',),
}

STATUS_PERMISSION = {
    'triaged': 'vulnerabilities.triage',
    'assigned': 'vulnerabilities.assign',
    'in_progress': 'vulnerabilities.work',
    'fixed': 'vulnerabilities.work',
    'ready_for_retest': 'vulnerabilities.work',
    'retesting': 'vulnerabilities.retest',
    'verified_fixed': 'vulnerabilities.retest',
    'waiting_for_auto_close': 'vulnerabilities.work',
    'closed': 'vulnerabilities.triage',
    'reopened': 'vulnerabilities.reopen',
    'rejected': 'vulnerabilities.triage',
    'risk_accepted': 'vulnerabilities.accept_risk',
}

RETEST_OUTCOMES = {'passed': 'verified_fixed', 'failed': 'reopened', 'partially_fixed': 'ready_for_retest'}
