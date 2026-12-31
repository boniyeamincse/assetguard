from django.db import migrations

# AUD-3. The one allowed change is what PostgreSQL does when a user is deleted: the link becomes empty,
# and the name stays.
CREATE = """
CREATE FUNCTION audit_refuse_change() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND NEW.user_id IS NULL AND OLD.user_id IS NOT NULL
       AND to_jsonb(NEW) - 'user_id' = to_jsonb(OLD) - 'user_id' THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'Audit entries cannot be changed or deleted' USING ERRCODE = 'integrity_constraint_violation';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE ON audit_auditlog
FOR EACH ROW EXECUTE FUNCTION audit_refuse_change();
"""
REMOVE = 'DROP TRIGGER audit_append_only ON audit_auditlog; DROP FUNCTION audit_refuse_change();'


class Migration(migrations.Migration):
    dependencies = [('audit', '0002_readable_entries')]

    operations = [migrations.RunSQL(CREATE, REMOVE)]
