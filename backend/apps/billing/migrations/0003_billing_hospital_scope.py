import django.db.models.deletion
from django.db import migrations, models


def backfill_hospital_scope(apps, schema_editor):
    Charge = apps.get_model("billing", "BillingChargeRequest")
    Invoice = apps.get_model("billing", "Invoice")
    InvoiceItem = apps.get_model("billing", "InvoiceItem")
    ServiceCatalog = apps.get_model("administration", "ServiceCatalog")
    Patient = apps.get_model("patients", "Patient")
    Hospital = apps.get_model("administration", "HospitalProfile")
    db = schema_editor.connection.alias

    active_hospitals = list(
        Hospital.objects.using(db)
        .filter(is_active=True)
        .values_list("id", flat=True)[:2]
    )
    sole_hospital_id = active_hospitals[0] if len(active_hospitals) == 1 else None

    for charge in Charge.objects.using(db).select_related("service").iterator():
        patient_hospital = (
            Patient.objects.using(db)
            .filter(id=charge.patient_id)
            .values_list("hospital_id", flat=True)
            .first()
        )
        service_hospital = (
            ServiceCatalog.objects.using(db)
            .filter(id=charge.service_id, department__isnull=False)
            .values_list("department__hospital_id", flat=True)
            .first()
        )
        if patient_hospital and service_hospital and patient_hospital != service_hospital:
            continue
        hospital_id = patient_hospital or service_hospital or sole_hospital_id
        if hospital_id:
            Charge.objects.using(db).filter(pk=charge.pk).update(hospital_id=hospital_id)

    for invoice in Invoice.objects.using(db).iterator():
        patient_hospital = (
            Patient.objects.using(db)
            .filter(id=invoice.patient_id)
            .values_list("hospital_id", flat=True)
            .first()
        )
        linked_hospitals = set(
            InvoiceItem.objects.using(db)
            .filter(invoice_id=invoice.pk, charge_request__hospital_id__isnull=False)
            .values_list("charge_request__hospital_id", flat=True)
            .distinct()
        )
        if len(linked_hospitals) > 1:
            continue
        charge_hospital = next(iter(linked_hospitals), None)
        if patient_hospital and charge_hospital and patient_hospital != charge_hospital:
            continue
        hospital_id = patient_hospital or charge_hospital or sole_hospital_id
        if hospital_id:
            Invoice.objects.using(db).filter(pk=invoice.pk).update(hospital_id=hospital_id)


class Migration(migrations.Migration):
    dependencies = [
        ("administration", "0001_initial"),
        ("billing", "0002_remove_invoiceitem_uq_invoice_item_charge_request_and_more"),
        ("patients", "0004_patientidentifier_verification_source"),
    ]

    operations = [
        migrations.AddField(
            model_name="billingchargerequest",
            name="hospital",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="billing_charge_requests",
                to="administration.hospitalprofile",
            ),
        ),
        migrations.AddField(
            model_name="invoice",
            name="hospital",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="billing_invoices",
                to="administration.hospitalprofile",
            ),
        ),
        migrations.RunPython(backfill_hospital_scope, migrations.RunPython.noop),
    ]
