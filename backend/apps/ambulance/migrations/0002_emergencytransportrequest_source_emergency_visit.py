import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("ambulance", "0001_initial"),
        ("emergency", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="emergencytransportrequest",
            name="source_emergency_visit",
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="ambulance_transport_request",
                to="emergency.emergencyvisit",
            ),
        ),
    ]
