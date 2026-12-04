"""Әрекеттер тарихын (action_log) жазатын көмекші функция."""
from sqlalchemy.orm import Session

from app.models import ActionLog, User


def log_action(db: Session, user: User | None, action: str,
               entity: str | None = None, entity_id: int | None = None,
               details: dict | None = None):
    """Әрекетті тарихқа қосады. commit-ті шақырған функция жасайды."""
    db.add(ActionLog(
        user_id=user.id if user else None,
        action=action,
        entity=entity,
        entity_id=entity_id,
        details=details,
    ))
