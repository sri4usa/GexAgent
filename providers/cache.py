
from schemas.data_contracts import StandardChain, RawOptionContract

class ChainCache:
	"""
	Handles delta-update caching for options chains. Computes diffs and updates Redis.
	"""
	def __init__(self, redis_client, logger):
		self.redis = redis_client
		self.logger = logger

	async def process_chain_pull(self, ticker: str, chain: StandardChain):
		"""
		Compare chain to cache, update cache, and return (full_chain, changed_contracts).
		"""
		# Load cached contracts from Redis
		cached = await self.redis.get_chain_cache(ticker)  # expects dict
		changed = []
		for contract in chain.contracts:
			cache_key = f"{contract.expiry}:{contract.strike}:{contract.option_type}"
			cached_contract = cached.get(cache_key) if cached else None
			if cached_contract is None or self._is_changed(contract, cached_contract):
				changed.append(contract)
			# Update cache for this contract
			await self.redis.set_chain_cache(
				ticker, contract.expiry, contract.strike,
				contract.option_type,
				{"iv": contract.iv, "delta": contract.delta, "gamma": contract.gamma,
				 "oi": contract.open_interest, "volume": contract.volume,
				 "last_updated": contract.fetched_at.isoformat()}
			)
		return chain, changed

	def _is_changed(self, new: RawOptionContract, cached: dict) -> bool:
		"""
		Compare fields that affect GEX calculation (OI, volume, IV).
		"""
		return (
			abs(new.open_interest - cached.get("oi", 0)) > 0 or
			abs(new.volume - cached.get("volume", 0)) > 0 or
			(new.iv is not None and abs(new.iv - cached.get("iv", 0)) > 0.001)
		)
