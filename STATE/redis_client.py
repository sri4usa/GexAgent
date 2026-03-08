"""
GEXRedisClient: Typed async Redis client for GEX state management.
Implements all ephemeral session state, cache, and alert helpers.
"""
import aioredis
import json
from typing import Optional, Any
from pydantic import ValidationError
from schemas.data_contracts import (
	GEXState, StandardChain, MacroCalendarState, ProviderStatus, CrossInstrumentState, Alert, Provider
)

REDIS_URL = "redis://localhost:6379/0"  # TODO: import from settings

class GEXRedisClient:
	"""Typed async Redis client for GEX state management."""
	def __init__(self, redis_url: str = REDIS_URL):
		self.redis_url = redis_url
		self.redis: Optional[aioredis.Redis] = None

	async def connect(self):
		if not self.redis:
			self.redis = await aioredis.from_url(self.redis_url, decode_responses=True, max_connections=20)

	async def close(self):
		if self.redis:
			await self.redis.close()
			self.redis = None

	# ── GEX State ─────────────────────────────────────────────
	async def set_gex_state(self, ticker: str, state: GEXState) -> None:
		await self.connect()
		key = f"gex_state:{ticker}"
		await self.redis.set(key, state.model_dump_json(), ex=300)

	async def get_gex_state(self, ticker: str) -> Optional[GEXState]:
		await self.connect()
		key = f"gex_state:{ticker}"
		raw = await self.redis.get(key)
		if not raw:
			return None
		try:
			return GEXState.model_validate_json(raw)
		except ValidationError:
			return None

	async def get_all_gex_states(self) -> dict[str, GEXState]:
		await self.connect()
		keys = await self.redis.keys("gex_state:*")
		if not keys:
			return {}
		values = await self.redis.mget(keys)
		result = {}
		for k, v in zip(keys, values):
			if v:
				try:
					result[k.split(":", 1)[1]] = GEXState.model_validate_json(v)
				except ValidationError:
					continue
		return result

	# ── Chain Cache ───────────────────────────────────────────
	async def set_chain_cache(self, ticker: str, expiry: str, strike: float, option_type: str, data: dict) -> None:
		await self.connect()
		key = f"chain_cache:{ticker}:{expiry}:{strike}:{option_type}"
		await self.redis.set(key, json.dumps(data), ex=600)

	async def get_chain_cache(self, ticker: str) -> dict[str, dict]:
		await self.connect()
		pattern = f"chain_cache:{ticker}:*"
		cursor = "0"
		result = {}
		while True:
			cursor, keys = await self.redis.scan(cursor=cursor, match=pattern, count=100)
			for key in keys:
				val = await self.redis.get(key)
				if val:
					result[key.split(":", 1)[1]] = json.loads(val)
			if cursor == "0":
				break
		return result

	async def set_chain_last_pull(self, ticker: str, chain: StandardChain) -> None:
		await self.connect()
		key = f"chain_last_pull:{ticker}"
		await self.redis.set(key, chain.model_dump_json(), ex=600)

	async def get_chain_last_pull(self, ticker: str) -> Optional[StandardChain]:
		await self.connect()
		key = f"chain_last_pull:{ticker}"
		raw = await self.redis.get(key)
		if not raw:
			return None
		try:
			return StandardChain.model_validate_json(raw)
		except ValidationError:
			return None

	# ── Rate Counter ──────────────────────────────────────────
	async def increment_rate_counter(self) -> int:
		import time, uuid
		await self.connect()
		now = int(time.time())
		req_id = str(uuid.uuid4())
		pipe = self.redis.pipeline()
		pipe.zadd("rate_counter", {req_id: now})
		pipe.zremrangebyscore("rate_counter", 0, now - 60)
		pipe.zcard("rate_counter")
		_, _, count = await pipe.execute()
		return count

	async def get_rate_count(self) -> int:
		import time
		await self.connect()
		now = int(time.time())
		await self.redis.zremrangebyscore("rate_counter", 0, now - 60)
		return await self.redis.zcard("rate_counter")

	# ── Session + Calendar ───────────────────────────────────
	async def set_session_context(self, ctx: dict) -> None:
		await self.connect()
		await self.redis.set("session_context", json.dumps(ctx), ex=3600)

	async def get_session_context(self) -> Optional[dict]:
		await self.connect()
		raw = await self.redis.get("session_context")
		if not raw:
			return None
		try:
			return json.loads(raw)
		except Exception:
			return None

	async def set_macro_calendar_state(self, state: MacroCalendarState) -> None:
		await self.connect()
		await self.redis.set("macro_calendar_state", state.model_dump_json(), ex=3600)

	async def get_macro_calendar_state(self) -> Optional[MacroCalendarState]:
		await self.connect()
		raw = await self.redis.get("macro_calendar_state")
		if not raw:
			return None
		try:
			return MacroCalendarState.model_validate_json(raw)
		except ValidationError:
			return None

	async def set_risk_free_rate(self, rate: float) -> None:
		await self.connect()
		await self.redis.set("risk_free_rate", str(rate), ex=86400)

	async def get_risk_free_rate(self) -> Optional[float]:
		await self.connect()
		raw = await self.redis.get("risk_free_rate")
		if not raw:
			return None
		try:
			return float(raw)
		except Exception:
			return None

	# ── Provider Status ──────────────────────────────────────
	async def set_provider_status(self, status: ProviderStatus) -> None:
		await self.connect()
		key = f"provider_status:{status.provider.value}"
		await self.redis.set(key, status.model_dump_json(), ex=120)

	async def get_provider_status(self, provider: Provider) -> Optional[ProviderStatus]:
		await self.connect()
		key = f"provider_status:{provider.value}"
		raw = await self.redis.get(key)
		if not raw:
			return None
		try:
			return ProviderStatus.model_validate_json(raw)
		except ValidationError:
			return None

	async def get_all_provider_statuses(self) -> dict[str, ProviderStatus]:
		await self.connect()
		keys = await self.redis.keys("provider_status:*")
		if not keys:
			return {}
		values = await self.redis.mget(keys)
		result = {}
		for k, v in zip(keys, values):
			if v:
				try:
					result[k.split(":", 1)[1]] = ProviderStatus.model_validate_json(v)
				except ValidationError:
					continue
		return result

	# ── Delta Pressure ───────────────────────────────────────
	async def set_delta_pressure(self, ticker: str, data: dict) -> None:
		await self.connect()
		key = f"delta_pressure:{ticker}"
		await self.redis.set(key, json.dumps(data), ex=86400)

	async def get_delta_pressure(self, ticker: str) -> Optional[dict]:
		await self.connect()
		key = f"delta_pressure:{ticker}"
		raw = await self.redis.get(key)
		if not raw:
			return None
		try:
			return json.loads(raw)
		except Exception:
			return None

	async def append_delta_pressure_history(self, ticker: str, entry: dict) -> None:
		await self.connect()
		key = f"delta_pressure_history:{ticker}"
		await self.redis.lpush(key, json.dumps(entry))
		await self.redis.ltrim(key, 0, 479)
		await self.redis.expire(key, 86400)

	# ── Flip Pressure ────────────────────────────────────────
	async def set_flip_pressure_current(self, ticker: str, level: str) -> None:
		await self.connect()
		key = f"flip_pressure_current:{ticker}"
		await self.redis.set(key, level, ex=300)

	async def get_flip_pressure_current(self, ticker: str) -> Optional[str]:
		await self.connect()
		key = f"flip_pressure_current:{ticker}"
		val = await self.redis.get(key)
		return val if val else None

	async def append_flip_pressure_log(self, ticker: str, entry: str) -> None:
		await self.connect()
		key = f"flip_pressure_log:{ticker}"
		await self.redis.lpush(key, entry)
		await self.redis.ltrim(key, 0, 29)
		await self.redis.expire(key, 1800)

	async def get_flip_pressure_log(self, ticker: str) -> list[str]:
		await self.connect()
		key = f"flip_pressure_log:{ticker}"
		return await self.redis.lrange(key, 0, 29)

	# ── Cross-Instrument ─────────────────────────────────────
	async def set_cross_instrument_state(self, state: CrossInstrumentState) -> None:
		await self.connect()
		await self.redis.set("cross_instrument_state", state.model_dump_json(), ex=300)

	async def get_cross_instrument_state(self) -> Optional[CrossInstrumentState]:
		await self.connect()
		raw = await self.redis.get("cross_instrument_state")
		if not raw:
			return None
		try:
			return CrossInstrumentState.model_validate_json(raw)
		except ValidationError:
			return None

	# ── Alerts ───────────────────────────────────────────────
	async def push_alert(self, alert: Alert) -> None:
		await self.connect()
		alert_json = alert.model_dump_json()
		await self.redis.lpush("alert_queue", alert_json)
		await self.redis.lpush("alert_history", alert_json)
		await self.redis.ltrim("alert_history", 0, 199)
		await self.redis.expire("alert_queue", 300)
		await self.redis.expire("alert_history", 86400)

	async def get_recent_alerts(self, n: int = 50) -> list[Alert]:
		await self.connect()
		raw_alerts = await self.redis.lrange("alert_history", 0, n - 1)
		result = []
		for raw in raw_alerts:
			try:
				result.append(Alert.model_validate_json(raw))
			except ValidationError:
				continue
		return result

	# ── Session Cleanup ─────────────────────────────────────
	async def flush_session_state(self) -> None:
		await self.connect()
		patterns = [
			"gex_state:*", "chain_cache:*", "chain_last_pull:*",
			"delta_pressure:*", "delta_pressure_history:*",
			"flip_pressure_current:*", "flip_pressure_log:*"
		]
		for pattern in patterns:
			keys = await self.redis.keys(pattern)
			if keys:
				await self.redis.delete(*keys)
		# Do NOT delete: alert_history, provider_status, session_context, macro_calendar_state
