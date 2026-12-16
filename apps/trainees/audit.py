class TraineeAuditAction:
    """Domain-scoped audit event names for apps.trainees."""

    CREATED = "trainee.created"
    UPDATED = "trainee.updated"
    TRAINER_ASSIGNED = "trainee.trainer_assigned"
    TRAINER_UNASSIGNED = "trainee.trainer_unassigned"
    DEACTIVATED = "trainee.deactivated"
    REACTIVATED = "trainee.reactivated"
