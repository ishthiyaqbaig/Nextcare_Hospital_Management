import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.opd.models import Encounter
from apps.patients.models import Patient


class EmrDeleteGuardQuerySet(models.QuerySet):
    """Block bulk physical deletion of longitudinal clinical EMR records (POL-11)."""

    def delete(self):
        raise PermissionError(
            f"{self.model.__name__} records cannot be hard-deleted (POL-11 / FR-EMR)."
        )


class NonDeletableEmrManager(models.Manager):
    def get_queryset(self):
        return EmrDeleteGuardQuerySet(self.model, using=self._db)


class AllergyStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    INACTIVE = "inactive", "Inactive"
    UNVERIFIED = "unverified", "Unverified"


class DiagnosisType(models.TextChoices):
    PROVISIONAL = "provisional", "Provisional"
    FINAL = "final", "Final"


class DiagnosisStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    RESOLVED = "resolved", "Resolved"
    CANCELLED = "cancelled", "Cancelled"


class NoteType(models.TextChoices):
    CONSULTATION = "consultation", "Consultation"
    PROGRESS = "progress", "Progress"
    DISCHARGE = "discharge", "Discharge"
    AMENDMENT = "amendment", "Amendment"


class NoteStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    FINAL = "final", "Final"
    AMENDED = "amended", "Amended"
    SUPERSEDED = "superseded", "Superseded"


class NoteVersionApprovalStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    FINAL = "final", "Final"
    APPROVED = "approved", "Approved"


class PatientAllergy(models.Model):
    """Canonical FR-EMR patient allergy & adverse reaction record (01 §7.14)."""

    objects = NonDeletableEmrManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="emr_allergies",
    )
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="recorded_allergies",
    )
    substance = models.CharField(max_length=160)
    reaction = models.CharField(max_length=240, null=True, blank=True)
    severity = models.CharField(max_length=20, null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=AllergyStatus.choices,
        default=AllergyStatus.ACTIVE,
    )
    onset_date = models.DateField(null=True, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_patient_allergies",
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="verified_patient_allergies",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "patient_allergies"
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(
                fields=["patient", "status"],
                name="idx_emr_allergy_pat_status",
            ),
            models.Index(
                fields=["patient", "created_at"],
                name="idx_emr_allergy_pat_created",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(substance=""),
                name="ck_emr_allergy_substance_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "PatientAllergy records cannot be hard-deleted (POL-11 / FR-EMR)."
        )

    def __str__(self) -> str:
        return f"{self.patient_id}: {self.substance} ({self.status})"


class ClinicalDiagnosis(models.Model):
    """Canonical FR-EMR encounter clinical diagnosis record (01 §7.11)."""

    objects = NonDeletableEmrManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        related_name="clinical_diagnoses",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="clinical_diagnoses",
    )
    code_system = models.CharField(max_length=30, null=True, blank=True)
    diagnosis_code = models.CharField(max_length=40, null=True, blank=True)
    diagnosis_text = models.CharField(max_length=300)
    diagnosis_type = models.CharField(
        max_length=20,
        choices=DiagnosisType.choices,
        default=DiagnosisType.PROVISIONAL,
    )
    is_primary = models.BooleanField(default=False)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="recorded_clinical_diagnoses",
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(
        max_length=20,
        choices=DiagnosisStatus.choices,
        default=DiagnosisStatus.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "clinical_diagnoses"
        ordering = ["-is_primary", "-recorded_at", "id"]
        indexes = [
            models.Index(
                fields=["encounter", "is_primary"],
                name="idx_emr_diag_enc_primary",
            ),
            models.Index(
                fields=["patient", "recorded_at"],
                name="idx_emr_diag_pat_recorded",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(diagnosis_text=""),
                name="ck_emr_diag_text_nonblank",
            ),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "ClinicalDiagnosis records cannot be hard-deleted (POL-11 / FR-EMR)."
        )

    def __str__(self) -> str:
        return f"{self.encounter_id}: {self.diagnosis_text} ({self.diagnosis_type})"


class ClinicalNote(models.Model):
    """Canonical FR-EMR clinical note header with immutable finalized versions (01 §7.12)."""

    objects = NonDeletableEmrManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    encounter = models.ForeignKey(
        Encounter,
        on_delete=models.PROTECT,
        related_name="clinical_notes",
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="clinical_notes",
    )
    note_type = models.CharField(
        max_length=40,
        choices=NoteType.choices,
        default=NoteType.CONSULTATION,
    )
    note_status = models.CharField(
        max_length=20,
        choices=NoteStatus.choices,
        default=NoteStatus.DRAFT,
    )
    current_version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_clinical_notes",
    )
    finalized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="finalized_clinical_notes",
    )
    finalized_at = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "clinical_notes"
        ordering = ["-created_at", "id"]
        indexes = [
            models.Index(
                fields=["patient", "encounter", "note_type"],
                name="idx_emr_note_pat_enc_type",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(current_version__gte=1),
                name="ck_emr_note_cur_ver_pos",
            ),
            models.CheckConstraint(
                condition=~Q(note_status__in=("final", "amended"))
                | (Q(finalized_by__isnull=False) & Q(finalized_at__isnull=False)),
                name="ck_emr_note_final_meta",
            ),
        ]

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        if "note_status" in field_names:
            instance._initial_status = values[field_names.index("note_status")]
        else:
            instance._initial_status = None
        if "current_version" in field_names:
            instance._initial_current_version = values[
                field_names.index("current_version")
            ]
        else:
            instance._initial_current_version = None
        return instance

    def save(self, *args, **kwargs):
        if not self._state.adding:
            init_status = getattr(self, "_initial_status", None)
            init_ver = getattr(self, "_initial_current_version", None)
            if init_status in (NoteStatus.FINAL, NoteStatus.AMENDED) and (
                self.note_status == NoteStatus.DRAFT
            ):
                raise PermissionError(
                    "Finalized clinical notes cannot revert to draft (POL-11 / FR-EMR)."
                )
            if init_ver is not None and self.current_version < init_ver:
                raise PermissionError(
                    "ClinicalNote current_version cannot decrease (POL-11 / FR-EMR)."
                )
        super().save(*args, **kwargs)
        self._initial_status = self.note_status
        self._initial_current_version = self.current_version

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "ClinicalNote records cannot be hard-deleted (POL-11 / FR-EMR)."
        )

    def __str__(self) -> str:
        return f"{self.encounter_id}: {self.note_type} v{self.current_version} ({self.note_status})"


class ClinicalNoteVersion(models.Model):
    """Immutable append-only clinical note version snapshot (01 §7.13)."""

    objects = NonDeletableEmrManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    clinical_note = models.ForeignKey(
        ClinicalNote,
        on_delete=models.PROTECT,
        related_name="versions",
    )
    version_number = models.PositiveIntegerField()
    content = models.JSONField()
    amendment_reason = models.TextField(null=True, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="authored_note_versions",
    )
    recorded_at = models.DateTimeField(default=timezone.now)
    supersedes_version = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="superseded_by_versions",
    )
    approval_status = models.CharField(
        max_length=20,
        choices=NoteVersionApprovalStatus.choices,
        default=NoteVersionApprovalStatus.DRAFT,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "clinical_note_versions"
        ordering = ["version_number", "recorded_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["clinical_note", "version_number"],
                name="uq_emr_note_ver_num",
            ),
            models.CheckConstraint(
                condition=Q(version_number__gte=1),
                name="ck_emr_note_ver_positive",
            ),
            models.CheckConstraint(
                condition=Q(version_number=1)
                | (
                    Q(supersedes_version__isnull=False)
                    & Q(amendment_reason__isnull=False)
                    & ~Q(amendment_reason="")
                ),
                name="ck_emr_note_ver_amend_meta",
            ),
        ]

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        if "approval_status" in field_names:
            instance._initial_approval_status = values[
                field_names.index("approval_status")
            ]
        else:
            instance._initial_approval_status = None
        return instance

    def save(self, *args, **kwargs):
        if not self._state.adding and getattr(
            self, "_initial_approval_status", None
        ) in (
            NoteVersionApprovalStatus.FINAL,
            NoteVersionApprovalStatus.APPROVED,
        ):
            raise PermissionError(
                "Finalized clinical note versions are immutable and cannot be modified (POL-11 / FR-EMR)."
            )
        super().save(*args, **kwargs)
        self._initial_approval_status = self.approval_status

    def delete(self, *args, **kwargs):
        raise PermissionError(
            "ClinicalNoteVersion records cannot be hard-deleted (POL-11 / FR-EMR)."
        )

    def __str__(self) -> str:
        return f"{self.clinical_note_id} v{self.version_number} ({self.approval_status})"
