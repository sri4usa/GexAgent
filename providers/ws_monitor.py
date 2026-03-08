
from datetime import datetime

class WebSocketPriceMonitor:
	"""
	Monitors underlying price via WebSocket and fires threshold events for immediate chain pulls.
	"""
	PRICE_THRESHOLD_PCT = 0.001  # 0.1%

	def __init__(self, event_bus, logger):
		self.event_bus = event_bus
		self.logger = logger
		self.last_prices = {}
		self.tier_timers = {}

	async def on_underlying_update(self, ticker: str, new_price: float):
		"""
		Handle price update, fire event if threshold exceeded, and reset poll timer.
		"""
		old_price = self.last_prices.get(ticker)
		if old_price and abs(new_price - old_price) / old_price > self.PRICE_THRESHOLD_PCT:
			await self.event_bus.publish(
				f"ws_price_threshold:{ticker}",
				{
					"ticker": ticker,
					"old_price": old_price,
					"new_price": new_price,
					"move_pct": (new_price - old_price) / old_price,
					"fired_at": datetime.utcnow().isoformat()
				}
			)
			if ticker in self.tier_timers:
				self.tier_timers[ticker].reset()
		self.last_prices[ticker] = new_price
