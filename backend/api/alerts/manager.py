"""
Implements the AlertManager for alert channel subscriptions and alert firing.
"""

import asyncio
from uuid import uuid4
from datetime import datetime
from state.redis_client import redis
from state.postgres_client import postgres
from schemas.data_contracts import Alert

class AlertManager:
    """Subscribes to all alert-trigger channels, creates Alert objects, pushes to Redis and Postgres."""

    ALERT_RULES = [
        ("price_flip_crossed:*",    "handle_flip_crossed"),
        ("pin_break:*",             "handle_pin_break"),
        ("put_wall_approach:*",     "handle_put_wall_approach"),
        ("gamma_trap:*",            "handle_gamma_trap"),
        ("unusual_oi:*",            "handle_unusual_oi"),
        ("macro_event_imminent",    "handle_macro_event"),
        ("regime_changed:*",        "handle_regime_change"),
        ("personality_changed:*",   "handle_personality_change"),
        ("provider_failover",       "handle_provider_failover"),
    ]

    async def handle_flip_crossed(self, channel: str, data: dict):
        ticker = channel.split(":")[1]
        flip_type = data["flip_type"]
        alert = Alert(
            alert_id=str(uuid4()),
            ticker=ticker,
            alert_type=f"{flip_type.upper()}_FLIP_CROSSED",
            color="RED",
            priority="critical",
            message=f"{ticker} crossed {flip_type} flip at {data['flip_level']:.2f}",
            triggered_at=datetime.utcnow(),
            context=data
        )
        await redis.push_alert(alert)
        await postgres.log_alert(alert)

    # ...implement other handlers as needed...

    async def start(self):
        # Subscribe to all alert channels and dispatch to handlers
        pass
