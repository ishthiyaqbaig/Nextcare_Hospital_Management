import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("mortuary", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="mortuaryrecord",
            name="source_emergency_visit_id",
            field=models.UUIDField(blank=True, null=True, unique=True),
        ),
        migrations.AddField(
            model_name="mortuaryrecord",
            name="source_encounter_id",
            field=models.UUIDField(blank=True, db_index=True, null=True),
        ),
    ]
