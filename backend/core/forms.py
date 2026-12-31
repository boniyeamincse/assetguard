def limit_choices(form, name, allowed):
    """Offer only these records, and the present one, so that saving a form does not clear a value the user cannot see."""
    current = getattr(form.instance, f'{name}_id')
    form.fields[name].queryset = allowed | allowed.model.objects.filter(pk=current)
