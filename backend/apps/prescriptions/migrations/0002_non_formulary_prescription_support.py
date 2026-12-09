# Generated for controlled non-formulary prescription item support (FR-RX)

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("prescriptions", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="prescription",
            name="non_formulary_review_confirmed",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="prescriptionitem",
            name="is_non_formulary",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="prescriptionitem",
            name="non_formulary_reason",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="prescriptionitem",
            name="medicine",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="prescription_items",
                to="prescriptions.medicine",
            ),
        ),
        migrations.AddConstraint(
            model_name="prescriptionitem",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("is_non_formulary", False), ("medicine__isnull", False)
                )
                | models.Q(("is_non_formulary", True), ("medicine__isnull", True)),
                name="ck_rx_item_formulary_ref",
            ),
        ),
        migrations.AddConstraint(
            model_name="prescriptionitem",
            constraint=models.CheckConstraint(
                condition=models.Q(("is_non_formulary", False))
                | (
                    ~models.Q(("non_formulary_reason", ""))
                    & ~models.Q(("medicine_name_snapshot", ""))
                    & ~models.Q(("generic_name_snapshot", ""))
                    & ~models.Q(("strength_snapshot", ""))
                    & ~models.Q(("dosage_form_snapshot", ""))
                ),
                name="ck_rx_item_nf_req_fields",
            ),
        ),
    ]
