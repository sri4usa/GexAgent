
"""
Base class for DATA agent sources.
Defines provider interface, normalization, rate-limit tracking, failover logic, and event publishing.
"""

import abc
import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from schemas.data_contracts import (
	StandardChain, StandardOHLCV, StandardQuote, RawOptionContract, Provider
)

logger = logging.getLogger("gex.providers.base")

CIRCUIT_BREAKER_THRESHOLD = 3
CIRCUIT_RESET_SECONDS = 300
RATE_LIMIT_THRESHOLD = 100
RATE_LIMIT_CRITICAL = 110

class DataProviderError(Exception):
	pass

class ProviderBase(abc.ABC):
	"""
	Abstract base class for all provider sources.
	Handles normalization, rate-limit tracking, failover, and event publishing.
	"""
	def __init__(self, redis, event_bus, postgres_client):
		self.redis = redis
		self.event_bus = event_bus
		self.postgres_client = postgres_client
		self.failure_count = {p: 0 for p in Provider}
		self.active_provider = Provider.SCHWAB
		self.last_reset = {p: None for p in Provider}

	async def track_request(self) -> int:
		"""Track outbound API requests for rate-limit management."""
		now = datetime.utcnow().timestamp()
		pipe = self.redis.pipeline()
		pipe.zadd("rate_counter", {str(now): now})
		pipe.zremrangebyscore("rate_counter", 0, now - 60)
		pipe.zcard("rate_counter")
		_, _, count = await pipe.execute()
		if count > RATE_LIMIT_THRESHOLD:
			await self.event_bus.publish(
				"rate_limit_approaching",
				{"current_rate": count, "threshold": RATE_LIMIT_THRESHOLD}
			)
		return count

	async def get_options_chain(self, ticker: str) -> StandardChain:
		"""Fetch and normalize options chain for a ticker."""
		count = await self.track_request()
		if count > RATE_LIMIT_CRITICAL:
			logger.warning("Rate limit critical, returning cached chain for %s", ticker)
			chain = await self.redis.get_chain_last_pull(ticker)
			if chain:
				chain.stale = True
				return chain
			raise DataProviderError("No cached chain available")

		try:
			result = await self._get_chain(ticker)
			await self.reset_failure_count(self.active_provider)
			return result
		except asyncio.TimeoutError:
			await self.increment_failure_count(self.active_provider)
			if self.failure_count[self.active_provider] >= CIRCUIT_BREAKER_THRESHOLD:
				await self.failover()
			raise DataProviderError(f"{self.active_provider} timeout")
		except Exception as e:
			logger.error(f"Provider {self.active_provider} error: {e}", exc_info=True)
			await self.increment_failure_count(self.active_provider)
			raise

	@abc.abstractmethod
	async def _get_chain(self, ticker: str) -> StandardChain:
		"""Provider-specific chain fetch and normalization."""
		pass

	async def get_ohlcv(self, ticker: str, timeframe: str) -> StandardOHLCV:
		count = await self.track_request()
		if count > RATE_LIMIT_CRITICAL:
			logger.warning("Rate limit critical, returning cached OHLCV for %s", ticker)
			bars = await self.redis.get_ohlcv_last_pull(ticker, timeframe)
			if bars:
				bars.stale = True
				return bars
			raise DataProviderError("No cached OHLCV available")
		return await self._get_ohlcv(ticker, timeframe)

	@abc.abstractmethod
	async def _get_ohlcv(self, ticker: str, timeframe: str) -> StandardOHLCV:
		pass

	async def get_quote(self, ticker: str) -> StandardQuote:
		count = await self.track_request()
		if count > RATE_LIMIT_CRITICAL:
			logger.warning("Rate limit critical, returning cached quote for %s", ticker)
			quote = await self.redis.get_quote_last_pull(ticker)
			if quote:
				quote.stale = True
				return quote
			raise DataProviderError("No cached quote available")
		return await self._get_quote(ticker)

	@abc.abstractmethod
	async def _get_quote(self, ticker: str) -> StandardQuote:
		pass

	async def reset_failure_count(self, provider: Provider):
		self.failure_count[provider] = 0
		self.last_reset[provider] = datetime.utcnow()

	async def increment_failure_count(self, provider: Provider):
		self.failure_count[provider] += 1

	async def failover(self):
		providers = [Provider.SCHWAB, Provider.IBKR, Provider.TRADIER, Provider.POLYGON]
		idx = providers.index(self.active_provider)
		next_idx = (idx + 1) % len(providers)
		next_provider = providers[next_idx]
		self.active_provider = next_provider
		await self.redis.set_provider_status(next_provider, "failover")
		await self.event_bus.publish("provider_failover", {"provider": next_provider})
		await self.postgres_client.log_provider_event("failover", next_provider)
		logger.warning(f"Provider failover: switched to {next_provider}")

	@staticmethod
	def normalize_contract(contract: dict, ticker: str, provider: Provider) -> RawOptionContract:
		"""
		Normalize raw contract dict to RawOptionContract.
		Handles SPX/SPXW distinction, vendor greeks, and field mapping.
		"""
		expiry = contract.get("expirationDate")[:10] if "expirationDate" in contract else contract.get("expiry")
		strike = float(contract.get("strike", contract.get("strikePrice", 0)))
		option_type = contract.get("type", contract.get("option_type", "call")).lower()
		option_type_enum = "call" if option_type == "call" else "put"
		is_0dte = contract.get("daysToExpiration", 1) == 0
		settlement_type = contract.get("settlementType", "P")
		is_spxw = False
		if ticker == "SPX":
			is_spxw = settlement_type == "P"
		elif ticker == "SPXW":
			is_spxw = True
		bid = float(contract.get("bid", 0))
		ask = float(contract.get("ask", 0))
		last = float(contract.get("last", 0))
		volume = int(contract.get("totalVolume", contract.get("volume", 0)))
		open_interest = int(contract.get("openInterest", 0))
		iv = float(contract.get("volatility", contract.get("iv", 0))) if contract.get("volatility") else None
		delta = float(contract.get("delta", 0)) if contract.get("delta") is not None else None
		gamma = float(contract.get("gamma", 0)) if contract.get("gamma") is not None else None
		vega = float(contract.get("vega", 0)) if contract.get("vega") is not None else None
		theta = float(contract.get("theta", 0)) if contract.get("theta") is not None else None
		fetched_at = datetime.utcnow()
		return RawOptionContract(
			ticker=ticker,
			expiry=expiry,
			strike=strike,
			option_type=option_type_enum,
			is_0dte=is_0dte,
			is_spxw=is_spxw,
			bid=bid,
			ask=ask,
			last=last,
			volume=volume,
			open_interest=open_interest,
			iv=iv,
			delta=delta,
			gamma=gamma,
			vega=vega,
			theta=theta,
			provider=provider,
			fetched_at=fetched_at
		)

	@staticmethod
	def normalize_chain(ticker: str, spot: float, contracts: List[RawOptionContract], provider: Provider) -> StandardChain:
		return StandardChain(
			ticker=ticker,
			spot=spot,
			fetched_at=datetime.utcnow(),
			provider=provider,
			contracts=contracts
		)

	@staticmethod
	def normalize_ohlcv(ticker: str, timeframe: str, bars: List[Dict[str, Any]], provider: Provider) -> StandardOHLCV:
		return StandardOHLCV(
			ticker=ticker,
			timeframe=timeframe,
			bars=bars,
			provider=provider
		)

	@staticmethod
	def normalize_quote(ticker: str, bid: float, ask: float, last: float, volume: int, timestamp: datetime) -> StandardQuote:
		return StandardQuote(
			ticker=ticker,
			bid=bid,
			ask=ask,
			last=last,
			volume=volume,
			timestamp=timestamp
		)
