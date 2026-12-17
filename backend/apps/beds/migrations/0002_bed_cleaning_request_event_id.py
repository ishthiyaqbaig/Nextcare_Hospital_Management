from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("beds", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="bed",
            name="cleaning_request_event_id",
            field=models.UUIDField(blank=True, db_index=True, null=True),
        ),
    ]
