from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("appointments", "0004_queuetoken_uq_queue_token_active_encounter")]
    operations = [
        migrations.CreateModel(name="PhoneBookingRequest", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("phone", models.CharField(max_length=16)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("handled", models.BooleanField(default=False)),
            ("doctor", models.ForeignKey(null=True, on_delete=models.PROTECT, to="appointments.doctorprofile")),
        ])
    ]
