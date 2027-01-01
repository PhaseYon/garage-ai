from datetime import UTC, datetime, timedelta

from sqlalchemy import case, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from garage_ebay.models import RateLimit


class TooManyError(Exception):
    def __init__(self, message: str, resets_at: datetime) -> None:
        super().__init__(message)
        self.wait_seconds = max(round((resets_at - datetime.now(UTC)).total_seconds()), 1)


class Limit:
    def __init__(self, name: str, most: int, per: timedelta, message: str) -> None:
        self.name = name
        self.most = most
        self.per = per
        self.message = message

    def spend(self, session: Session, who: object) -> None:
        over = RateLimit.resets_at <= func.now()
        fresh = func.now() + self.per
        used, resets_at = session.execute(
            insert(RateLimit)
            .values(key=f"{self.name}:{who}", used=1, resets_at=fresh)
            .on_conflict_do_update(
                index_elements=[RateLimit.key],
                set_={
                    "used": case((over, 1), else_=RateLimit.used + 1),
                    "resets_at": case((over, fresh), else_=RateLimit.resets_at),
                },
            )
            .returning(RateLimit.used, RateLimit.resets_at)
        ).one()
        session.commit()
        if used > self.most:
            raise TooManyError(self.message, resets_at)


REQUESTS = Limit(
    "requests", 300, timedelta(minutes=1), "That's a lot at once. Wait a minute, then try again."
)
SCANS = Limit("scans", 300, timedelta(days=1), "This garage has reached its 300 boxes for today.")
INVITES = Limit("invites", 20, timedelta(days=1), "This garage has sent its 20 invites for today.")
