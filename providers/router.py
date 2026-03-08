
from typing import Optional
from .schwab import SchwabProvider
from .ibkr import IBKRProvider
from .tradier import TradierProvider
from .polygon import PolygonProvider
from schemas.data_contracts import Provider, StandardChain

class ProviderRouter:
	"""
	Main entry point for all data requests. Handles provider selection, failover, rate limiting, and polling.
	"""
	CIRCUIT_BREAKER_THRESHOLD = 3
	CIRCUIT_RESET_SECONDS = 300
	FAILOVER_ORDER = [Provider.SCHWAB, Provider.IBKR, Provider.TRADIER, Provider.POLYGON]

	def __init__(self, redis_client, event_bus, logger, config):
		self.redis = redis_client
		self.event_bus = event_bus
		self.logger = logger
		self.config = config
		self.providers = {
			Provider.SCHWAB: SchwabProvider(redis_client, event_bus, logger, config),
			Provider.IBKR: IBKRProvider(None, redis_client, event_bus, logger, config),
			Provider.TRADIER: TradierProvider(None, redis_client, event_bus, logger, config),
			Provider.POLYGON: PolygonProvider(None, redis_client, event_bus, logger, config),
		}
		self.active_provider = Provider.SCHWAB
		self.failure_count = {p: 0 for p in self.FAILOVER_ORDER}

	async def track_request(self) -> int:
		"""
		Track API requests for rate limiting. Publishes RateLimitApproachingEvent if needed.
		"""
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

	async def get_options_chain(self, ticker: str, expiry: Optional[str] = None) -> StandardChain:
		"""
		Route options chain request to active provider. Handles failover and rate limiting.
		"""
		await self.track_request()
		provider = self.active_provider
		try:
			chain = await self.providers[provider].get_options_chain(ticker, expiry)
			await self.reset_failure_count(provider)
			return chain
		except Exception as e:
			await self.increment_failure_count(provider)
			if self.failure_count[provider] >= self.CIRCUIT_BREAKER_THRESHOLD:
				await self.failover()
			raise

	async def failover(self):
		"""
		Switch to next provider in failover order. Publishes ProviderFailoverEvent and logs event.
		"""
		idx = self.FAILOVER_ORDER.index(self.active_provider)
		next_idx = (idx + 1) % len(self.FAILOVER_ORDER)
		self.active_provider = self.FAILOVER_ORDER[next_idx]
		await self.event_bus.publish("provider_failover", {
			"from": self.FAILOVER_ORDER[idx],
			"to": self.active_provider,
			"timestamp": datetime.utcnow().isoformat()
		})
		# Log to Postgres (pseudo-code)
		# await self.logger.log_provider_event("failover", ...)

	async def reset_failure_count(self, provider: Provider):
		"""
		Reset failure count for a provider.
		"""
		self.failure_count[provider] = 0

	async def increment_failure_count(self, provider: Provider):
		"""
		Increment failure count for a provider.
		"""
		self.failure_count[provider] += 1
