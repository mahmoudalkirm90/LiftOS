class UserAuditAction:
    """Domain-scoped audit event names for the users/auth app (no core migrations needed)."""
 
    LOGIN = "auth.login"
    LOGOUT = "auth.logout"
    PROFILE_UPDATED = "auth.profile_updated"
    PASSWORD_CHANGED = "auth.password_changed"