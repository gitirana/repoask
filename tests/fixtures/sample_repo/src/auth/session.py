from datetime import datetime, timedelta

SESSION_TIMEOUT = timedelta(minutes=30)


class Session:
    def __init__(self, user_id: str, last_seen: datetime) -> None:
        self.user_id = user_id
        self.last_seen = last_seen

    def is_expired(self, now: datetime) -> bool:
        return now - self.last_seen > SESSION_TIMEOUT
