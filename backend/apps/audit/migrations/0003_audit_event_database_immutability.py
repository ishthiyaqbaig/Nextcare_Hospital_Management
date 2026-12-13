from django.db import migrations


def install_audit_immutability_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(
        """
        CREATE OR REPLACE FUNCTION nextcare_reject_audit_event_mutation()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'AuditEvent records are append-only.'
                USING ERRCODE = '55000';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    schema_editor.execute(
        """
        CREATE TRIGGER trg_audit_events_immutable
        BEFORE UPDATE OR DELETE ON audit_events
        FOR EACH ROW EXECUTE FUNCTION nextcare_reject_audit_event_mutation();
        """
    )


def remove_audit_immutability_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute("DROP TRIGGER IF EXISTS trg_audit_events_immutable ON audit_events")
    schema_editor.execute("DROP FUNCTION IF EXISTS nextcare_reject_audit_event_mutation()")


class Migration(migrations.Migration):
    dependencies = [("audit", "0002_initial")]

    operations = [
        migrations.RunPython(
            install_audit_immutability_trigger,
            reverse_code=remove_audit_immutability_trigger,
        ),
    ]
