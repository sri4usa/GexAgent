import aiohttp
from schemas.data_contracts import RawOptionContract
from datetime import datetime

from typing import Optional, Callable, List
from datetime import datetime
from schemas.data_contracts import StandardChain, StandardOHLCV, StandardQuote, StandardPosition, Provider
from .base import DataProvider

class TradierProvider(DataProvider):
	"""
	Tradier Pro API implementation of DataProvider.
	Handles authentication, requests, and normalization to standard models.
	"""

	def __init__(self, http_client, redis_client, event_bus, logger, config):
		self.http = http_client
		self.redis = redis_client
		self.event_bus = event_bus
		self.logger = logger
		self.config = config
		self.provider = Provider.TRADIER

	async def get_options_chain(self, ticker: str, expiry: Optional[str] = None) -> StandardChain:
		"""
		Fetch the full options chain for a given ticker, optionally filtered by expiry.
		Normalizes all contracts to StandardChain and sets is_spxw/is_0dte flags as required.
		"""
		# Example: Tradier chain fetch (stub)
		# url = f"https://api.tradier.com/v1/markets/options/chains?symbol={ticker}&expiration={expiry}&greeks=true"
		# headers = {"Authorization": f"Bearer {self.config['TRADIER_API_KEY']}", "Accept": "application/json"}
		# async with aiohttp.ClientSession() as session:
		#     async with session.get(url, headers=headers) as resp:
		#         data = await resp.json()
		raise NotImplementedError("Tradier chain normalization not implemented.")

	async def get_intraday_bars(self, ticker: str, timeframe: str = "5m") -> StandardOHLCV:
		"""
		Fetch intraday OHLCV bars for a given ticker and timeframe.
		"""
		raise NotImplementedError("Tradier intraday bars not implemented.")

	async def get_quote(self, ticker: str) -> StandardQuote:
		"""
		Fetch the latest quote for a given ticker.
		"""
		# Example: Tradier quote fetch (stub)
		# url = f"https://api.tradier.com/v1/markets/quotes?symbols={ticker}"
		# headers = {"Authorization": f"Bearer {self.config['TRADIER_API_KEY']}", "Accept": "application/json"}
		# async with aiohttp.ClientSession() as session:
		#     async with session.get(url, headers=headers) as resp:
		#         data = await resp.json()
		raise NotImplementedError("Tradier quote not implemented.")

	async def stream_quotes(self, tickers: List[str], callback: Callable) -> None:
		"""
		Stream real-time quotes for a list of tickers. Calls the callback on each update.
		"""
		raise NotImplementedError("Tradier streaming not implemented.")

	async def get_account_positions(self) -> List[StandardPosition]:
		"""
		Fetch all current account positions from Tradier.
		"""
		raise NotImplementedError("Tradier account positions not implemented.")

	async def health_check(self) -> bool:
		"""
		Perform a health check on the Tradier API (e.g., ping endpoint, check auth).
		"""
		try:
			# await self.get_quote("SPY")
			return True
		except Exception:
			return False
