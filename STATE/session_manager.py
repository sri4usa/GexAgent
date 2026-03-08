"""
SessionManager: Session clock and poll tier manager for GEX trading sessions.
"""
from datetime import time, datetime
from enum import Enum
from typing import Optional

SESSIONS = {
    "pre_market":  (time(0, 0),   time(9, 30)),
    "morning":     (time(9, 30),  time(10, 30)),
    "mid":         (time(10, 30), time(15, 0)),
    "power_hour":  (time(15, 0),  time(16, 0)),
    "after_hours": (time(16, 0),  time(23, 59)),
}

class Session(Enum):
    PRE_MARKET = "pre_market"
    MORNING = "morning"
    MID = "mid"
    POWER_HOUR = "power_hour"
    AFTER_HOURS = "after_hours"


import pytz
from schemas.data_contracts import Session as SessionEnum
from schemas.event_bus_events import SessionTransitionEvent
from STATE.redis_client import GEXRedisClient
from STATE.event_bus import GEXEventBus
from STATE.postgres_client import GEXPostgresClient

POLL_TIERS = {
    "pre_market": {"SPY": 3, "SPX": 3, "QQQ": 3, "IWM": 3},
    "morning":    {"SPY": 2, "SPX": 2, "QQQ": 2, "IWM": 3},
    "mid":        {"SPY": 2, "SPX": 2, "QQQ": 2, "IWM": 3},
    "power_hour": {"SPY": 1, "SPX": 1, "QQQ": 2, "IWM": 2},
    "after_hours":{"SPY": 3, "SPX": 3, "QQQ": 3, "IWM": 3},
}

class SessionManager:
    """Session clock and poll tier manager for GEX trading sessions."""
    def __init__(self):
        self.tz = pytz.timezone("US/Eastern")

    def get_current_session(self) -> Session:
        now = datetime.now(self.tz).time()
        for name, (start, end) in SESSIONS.items():
            if start <= now < end:
                return Session[name.upper()]
        return Session.AFTER_HOURS

    def get_poll_tiers(self, session: Session) -> dict[str, int]:
        return POLL_TIERS.get(session.value, {})

    def minutes_to_next_session(self) -> int:
        now = datetime.now(self.tz)
        now_time = now.time()
        for name, (start, end) in SESSIONS.items():
            if start <= now_time < end:
                # Find next session start
                session_names = list(SESSIONS.keys())
                idx = session_names.index(name)
                next_idx = (idx + 1) % len(session_names)
                next_name = session_names[next_idx]
                next_start = SESSIONS[next_name][0]
                next_dt = now.replace(hour=next_start.hour, minute=next_start.minute, second=0, microsecond=0)
                if next_dt <= now:
                    next_dt = next_dt.replace(day=now.day + 1)
                delta = next_dt - now
                return int(delta.total_seconds() // 60)
        return 0

    async def on_session_transition(self, from_session: Session, to_session: Session) -> None:
        # 1. Update session_context in Redis
        redis = GEXRedisClient()
        session_ctx = {
            "current_session": to_session.value,
            "session_start": datetime.now(self.tz).isoformat(),
            "next_session": None,  # Could compute next session
            "next_session_start": None,
            "minutes_to_next": self.minutes_to_next_session(),
            "poll_tiers": self.get_poll_tiers(to_session)
        }
        await redis.set_session_context(session_ctx)
        # 2. Publish SessionTransitionEvent
        event_bus = GEXEventBus()
        event = SessionTransitionEvent(
            from_session=from_session.value,
            to_session=to_session.value,
            transitioned_at=datetime.now(self.tz),
            new_poll_tiers=self.get_poll_tiers(to_session)
        )
        await event_bus.publish("session_transition", event)
        # 3. Log to session_log in Postgres
        pg = GEXPostgresClient()
        summary = {
            "date": datetime.now(self.tz).date().isoformat(),
            "ticker": None,
            "opened_above_flip": None,
            "closed_above_flip": None,
            "dominant_regime": None
        }
        await pg.log_session_summary(summary)
