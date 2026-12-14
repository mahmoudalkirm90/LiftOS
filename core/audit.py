from django.conf import settings
from django.db import models

from core.exceptions import BusinessRuleError


class AppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise BusinessRuleError(
            message="AuditLog is append-only and cannot be updated.",
            code="AUDIT_LOG_IMMUTABLE",
        )

    def delete(self):
        raise BusinessRuleError(
            message="AuditLog is append-only and cannot be deleted.",
            code="AUDIT_LOG_IMMUTABLE",
        )


class CoreAuditAction:
    """Generic cross-app action constants; domain apps define their own <domain>.<event> keys."""

    CREATE = "core.create"
    UPDATE = "core.update"
    DEACTIVATE = "core.deactivate"


class AuditLog(models.Model):
    """
    Project-wide append-only audit ledger.
    Open action field (domain.event) + metadata JSON allow every future LiftOS app
    (Staff, Plans, Subscriptions, Payments, Attendance) to log without core migrations.
    """

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=64, db_index=True)
    target_model = models.CharField(max_length=64, db_index=True)
    target_id = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    old_values = models.JSONField(null=True, blank=True)
    new_values = models.JSONField(null=True, blank=True)
    metadata = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        db_table = "audit_logs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["target_model", "target_id"]),
        ]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise BusinessRuleError(
                message="AuditLog records are immutable once written.",
                code="AUDIT_LOG_IMMUTABLE",
            )
        super().save(*args, **kwargs)

    # Prevent delete by override delete method 
    def delete(self, *args, **kwargs):
        raise BusinessRuleError(
            message="AuditLog records cannot be deleted.",
            code="AUDIT_LOG_IMMUTABLE",
        )


def get_client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def snapshot_fields(instance, fields: tuple[str, ...]) -> dict:
    """Capture a JSON-safe snapshot of tracked model fields for old/new audit diffs."""
    return {field: getattr(instance, field, None) for field in fields}


def record_audit_event(
    *,
    request,
    actor,
    action: str,
    target_model: str,
    target_id: int | str | None = None,
    old_values: dict | None = None,
    new_values: dict | None = None,
    metadata: dict | None = None,
) -> AuditLog:
    merged_metadata = dict(metadata or {})
    if request is not None:
        user_agent = request.META.get("HTTP_USER_AGENT")
        if user_agent and "user_agent" not in merged_metadata:
            merged_metadata["user_agent"] = user_agent[:255]

    return AuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        target_model=target_model,
        target_id=str(target_id) if target_id is not None else None,
        old_values=old_values,
        new_values=new_values,
        metadata=merged_metadata or None,
        ip_address=get_client_ip(request) if request is not None else None,
    )
