---
name: building-backend-modules
description: Use when adding or changing AssetGuard Django code - models, migrations, services, selectors, views, forms, URLs, permissions, audit entries or their tests in backend/apps or backend/core.
---

# Building Backend Modules

Views handle HTTP, services change data, selectors read it. Read `docs/modules/README.md` for what each module owns and may import.

## Pattern

Permissions: `core/permissions/`, explained in `docs/modules/accounts.md` under "For developers". `record()` is in `apps/audit/services.py`; add the action to `apps/audit/actions.py`. For a complete example, read `apps/targets`.

```python
# apps/targets/services/approval.py
@transaction.atomic
def approve_target(*, target_id, actor, permission_note):
    target = Target.objects.select_for_update().get(pk=target_id)
    if not can(actor, 'targets.approve', target):
        raise PermissionDenied
    if target.approval_status != 'pending':
        raise InvalidTransition(f'Cannot approve a target that is {target.approval_status}')
    if not permission_note.strip():  # ACC-5a
        raise ValidationError('State why scanning this target is permitted.')
    old = target.approval_status
    target.approval_status = 'approved'
    target.approved_by = actor
    target.approved_at = timezone.now()
    target.permission_note = permission_note
    target.save(update_fields=['approval_status', 'approved_by', 'approved_at', 'permission_note', 'updated_at'])
    record(actor, 'target.approved', target, old=old, new='approved')
    return target


# apps/targets/views.py
@login_required
@require_POST
def target_approve(request, pk):
    target = get_object_or_404(visible_targets(request.user), pk=pk)  # hidden: 404
    form = ApprovalForm(request.POST)
    if not form.is_valid():
        return render(request, 'targets/target_detail.html', {'target': target, 'form': form}, status=422)
    approve_target(target_id=target.pk, actor=request.user, **form.cleaned_data)  # forbidden: 403
    return redirect('targets:target_detail', pk=pk)
```

## Checklist

- **Model:** database constraints for every rule that must hold; `PROTECT` where history matters; an index for each common filter.
- **Migration:** run `makemigrations`, then read the file. Move data in a separate migration, and test it with existing rows. Add, copy, then remove in a later release.
- **Service:** permission, lock, validate, change, audit, all in one transaction. Send notifications and jobs with `transaction.on_commit`.
- **Selector:** starts from what the user may see; uses `select_related` and `prefetch_related`.
- **View:** no business rules. User input goes through a form.
- **Template:** a POST form with `{% csrf_token %}` for each action. Never use `|safe` on user or scan data.
- **App:** `name = 'apps.<module>'`, added to `INSTALLED_APPS`, and URLs to `config/urls.py`.

## Code standard

`make lint` enforces style, security, Django, complexity and time-zone rules. It cannot check these:

- Fix the module's entries in `docs/development/known-defects.md` before adding to it. Each fix gets a test that failed first.
- Extend the existing code; do not write a second version beside it.
- Names say what a thing is or does. Comment only why, never what.
- Put a rule in one place, and choices in `TextChoices`, not repeated strings.
- Raise a specific error. Never catch `Exception` to hide a problem.
- Use a `# noqa` only for one named rule, with the reason beside it.

## Tests to write

Success; each refused state; every role, including signed out; another team's record; GET changes nothing; the same request twice; and the query count for lists.
