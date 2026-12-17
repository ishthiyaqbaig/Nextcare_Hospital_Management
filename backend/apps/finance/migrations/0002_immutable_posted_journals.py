from django.db import migrations


FORWARD_SQL = """
CREATE OR REPLACE FUNCTION fin_prevent_posted_entry_mutation() RETURNS trigger AS $$
BEGIN
    IF OLD.status = 'posted' THEN
        RAISE EXCEPTION 'Posted finance journal entries are immutable';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER fin_journal_entry_immutable
BEFORE UPDATE OR DELETE ON fin_journal_entries
FOR EACH ROW EXECUTE FUNCTION fin_prevent_posted_entry_mutation();

CREATE OR REPLACE FUNCTION fin_prevent_posted_line_mutation() RETURNS trigger AS $$
DECLARE entry_status varchar(12);
BEGIN
    SELECT status INTO entry_status FROM fin_journal_entries WHERE id = OLD.entry_id;
    IF TG_OP = 'UPDATE' AND NEW.entry_id <> OLD.entry_id THEN
        SELECT status INTO entry_status FROM fin_journal_entries WHERE id = NEW.entry_id;
    END IF;
    IF entry_status = 'posted' THEN
        RAISE EXCEPTION 'Lines for posted finance journal entries are immutable';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER fin_journal_line_immutable
BEFORE UPDATE OR DELETE ON fin_journal_lines
FOR EACH ROW EXECUTE FUNCTION fin_prevent_posted_line_mutation();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS fin_journal_line_immutable ON fin_journal_lines;
DROP TRIGGER IF EXISTS fin_journal_entry_immutable ON fin_journal_entries;
DROP FUNCTION IF EXISTS fin_prevent_posted_line_mutation();
DROP FUNCTION IF EXISTS fin_prevent_posted_entry_mutation();
"""


class Migration(migrations.Migration):
    dependencies = [("finance", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]
