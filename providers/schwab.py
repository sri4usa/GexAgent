
import aiohttp
import asyncio
import time
from uuid import uuid4
from typing import Optional, Callable, List
from datetime import datetime
from schemas.data_contracts import StandardChain, StandardOHLCV, StandardQuote, StandardPosition, Provider, RawOptionContract
from .base import DataProvider




class SchwabProvider(DataProvider):
	"""
	Schwab API implementation of DataProvider.
	Handles authentication, rate limiting, and normalization to standard models.
	"""


	async def _get_access_token(self) -> str:
		"""
		Retrieve and refresh Schwab OAuth2 access token from Redis if needed.
		"""
		token = await self.redis.get("schwab_access_token")
		if token:
			return token
		# Attempt refresh (simplified, real implementation should handle refresh token logic)
		refresh_token = await self.redis.get("schwab_refresh_token")
		if not refresh_token:
			raise Exception("No Schwab refresh token available")
		# ...refresh logic here...
		# For now, raise to indicate not implemented
		raise NotImplementedError("Schwab token refresh not implemented")

	async def _log_api_call(self, endpoint: str, ticker: str, start_time: float, status_code: int, record_count: int):
		duration_ms = int((time.time() - start_time) * 1000)
		self.logger.info({
			"provider": "schwab",
			"endpoint": endpoint,
			"ticker": ticker,
			"timestamp": datetime.utcnow().isoformat(),
			"duration_ms": duration_ms,
			"status_code": status_code,
			"record_count": record_count
		})

	async def _track_request(self) -> int:
		now = time.time()
		pipe = self.redis.pipeline()
		pipe.zadd("rate_counter", {str(uuid4()): now})
		pipe.zremrangebyscore("rate_counter", 0, now - 60)
		pipe.zcard("rate_counter")
		_, _, count = await pipe.execute()
		if count > 100:
			await self.event_bus.publish("rate_limit_approaching", {
				"current_rate": count,
				"threshold": 100
			})
		return count

	def _normalize_chain(self, data: dict, ticker: str) -> list:
		"""
		Normalize Schwab chain response to list of RawOptionContract.
		Handles is_spxw and is_0dte logic per contract.
		"""
		contracts = []
		spot = data.get("underlyingPrice")
		now = datetime.utcnow()
		for side in ("callExpDateMap", "putExpDateMap"):
			exp_map = data.get(side, {})
			for expiry_key, strikes in exp_map.items():
				expiry = expiry_key.split(":")[0]  # 'YYYY-MM-DD'
				for strike, contracts_list in strikes.items():
					for c in contracts_list:
						# Determine is_spxw and is_0dte
						settlement_type = c.get("settlementType")
						is_spxw = settlement_type == "P"
						# 0DTE: daysToExpiration == 0
						is_0dte = c.get("daysToExpiration", 1) == 0
						contracts.append(RawOptionContract(
							ticker=ticker,
							expiry=expiry,
							strike=float(strike),
							option_type="call" if side == "callExpDateMap" else "put",
							is_0dte=is_0dte,
							is_spxw=is_spxw,
							bid=c.get("bid", 0.0),
							ask=c.get("ask", 0.0),
							last=c.get("last", 0.0),
							volume=c.get("totalVolume", 0),
							open_interest=c.get("openInterest", 0),
							iv=c.get("volatility", None),
							delta=c.get("delta", None),
							gamma=c.get("gamma", None),
							vega=c.get("vega", None),
							theta=c.get("theta", None),
							provider=self.provider,
							fetched_at=now
						))
		return contracts

	def __init__(self, redis_client, event_bus, logger, config):
		self.redis = redis_client
		self.event_bus = event_bus
		self.logger = logger
		self.config = config
		self.provider = Provider.SCHWAB

	async def get_options_chain(self, ticker: str, expiry: Optional[str] = None) -> StandardChain:
		"""
		Fetch the full options chain for a given ticker, optionally filtered by expiry.
		Normalizes all contracts to StandardChain and sets is_spxw/is_0dte flags as required.
		"""
		await self._track_request()
		access_token = await self._get_access_token()
		endpoint = f"/chains?symbol={ticker}&includeUnderlyingQuote=true&range=ALL&strikeCount=50"
		url = f"https://api.schwabapi.com/marketdata/v1{endpoint}"
		headers = {"Authorization": f"Bearer {access_token}"}
		start_time = time.time()
		async with aiohttp.ClientSession() as session:
			async with session.get(url, headers=headers) as resp:
				status = resp.status
				data = await resp.json()
		# Log API call
		contracts = []
		if status == 200:
			contracts = self._normalize_chain(data, ticker)
			record_count = len(contracts)
		else:
			record_count = 0
		await self._log_api_call(endpoint, ticker, start_time, status, record_count)
		if status != 200:
			raise Exception(f"Schwab API error: {status}")
		# Optionally filter by expiry
		if expiry:
			contracts = [c for c in contracts if c.expiry == expiry]
		# Build StandardChain
		chain = StandardChain(
			ticker=ticker,
			spot=data.get("underlyingPrice", 0.0),
			fetched_at=datetime.utcnow(),
			provider=self.provider,
			contracts=contracts
		)
		return chain

	async def get_intraday_bars(self, ticker: str, timeframe: str = "5m") -> StandardOHLCV:
		"""
		Fetch intraday OHLCV bars for a given ticker and timeframe.
		"""
		await self._track_request()
		access_token = await self._get_access_token()
		endpoint = f"/pricehistory?symbol={ticker}&periodType=day&period=1&frequencyType=minute&frequency={timeframe.replace('m','')}"
		url = f"https://api.schwabapi.com/marketdata/v1{endpoint}"
		headers = {"Authorization": f"Bearer {access_token}"}
		start_time = time.time()
		async with aiohttp.ClientSession() as session:
			async with session.get(url, headers=headers) as resp:
				status = resp.status
				data = await resp.json()
		bars = data.get("candles", [])
		await self._log_api_call(endpoint, ticker, start_time, status, len(bars))
		if status != 200:
			raise Exception(f"Schwab API error: {status}")
		return StandardOHLCV(
			ticker=ticker,
			timeframe=timeframe,
			bars=bars,
			provider=self.provider
		)

	async def get_quote(self, ticker: str) -> StandardQuote:
		"""
		Fetch the latest quote for a given ticker.
		"""
		await self._track_request()
		access_token = await self._get_access_token()
		endpoint = f"/quotes/{ticker}"
		url = f"https://api.schwabapi.com/marketdata/v1{endpoint}"
		headers = {"Authorization": f"Bearer {access_token}"}
		start_time = time.time()
		async with aiohttp.ClientSession() as session:
			async with session.get(url, headers=headers) as resp:
				status = resp.status
				data = await resp.json()
		quote = data.get(ticker, {})
		await self._log_api_call(endpoint, ticker, start_time, status, 1)
		if status != 200:
			raise Exception(f"Schwab API error: {status}")
		return StandardQuote(
			ticker=ticker,
			bid=quote.get("bidPrice", 0.0),
			ask=quote.get("askPrice", 0.0),
			last=quote.get("lastPrice", 0.0),
			volume=quote.get("totalVolume", 0),
			timestamp=datetime.utcnow()
		)

	async def stream_quotes(self, tickers: List[str], callback: Callable) -> None:
		"""
		Stream real-time quotes for a list of tickers using Schwab WebSocket.
		Not implemented: Schwab WebSocket streaming is not available in this build.
		"""
		# Production note: Implement using wss://streamer.schwab.com and LEVELONE_EQUITIES service.
		raise NotImplementedError("Schwab WebSocket streaming is not implemented. Use polling or implement WebSocket client.")

	async def get_account_positions(self) -> List[StandardPosition]:
		"""
		Fetch all current account positions from Schwab.
		Not implemented: Schwab account positions API is not available in this build.
		"""
		# Production note: Implement using Schwab account API if/when available.
		raise NotImplementedError("Schwab account positions not implemented. No API endpoint available.")

	async def health_check(self) -> bool:
		"""
		Perform a health check on the Schwab API (e.g., ping endpoint, check auth).
		"""
		try:
			await self.get_quote("SPY")
			return True
		except Exception:
			return False
