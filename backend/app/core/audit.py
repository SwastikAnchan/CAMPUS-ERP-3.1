from app.models.all_models import AuditLog


def audit(db, actor_id: int, action: str, target_type: str, target_id: int, **details):
    db.add(AuditLog(actor_id=actor_id, action=action, target_type=target_type,
                    target_id=target_id, details=details))
