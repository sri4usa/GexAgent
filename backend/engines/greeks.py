
"""
Greek Engine — Pure Computation Layer
=====================================
Takes StandardChain, returns EnrichedChain with BS-computed greeks.
No I/O, no side effects. NumPy for vectorized calculations.
"""

import numpy as np
from typing import List
from datetime import datetime
from schemas.data_contracts import (
	StandardChain, EnrichedChain, EnrichedContract, OptionType, CalculationMode
)

# Black-Scholes Greeks (vectorized)
def bs_greeks(
	spot: float,
	strikes: np.ndarray,
	expiry_dates: List[str],
	option_types: np.ndarray,
	ivs: np.ndarray,
	risk_free: float,
	current_date: datetime,
):
	# Calculate time to expiry in years
	dte = np.array([
		(datetime.strptime(expiry, "%Y-%m-%d") - current_date).days / 365.0
		for expiry in expiry_dates
	])
	# Avoid negative/zero DTE
	dte = np.maximum(dte, 1e-6)

	# Calculate d1, d2
	with np.errstate(divide='ignore', invalid='ignore'):
		d1 = (np.log(spot / strikes) + (risk_free + 0.5 * ivs ** 2) * dte) / (ivs * np.sqrt(dte))
		d2 = d1 - ivs * np.sqrt(dte)

	# Standard normal PDF and CDF
	norm_cdf = lambda x: 0.5 * (1 + np.erf(x / np.sqrt(2)))
	norm_pdf = lambda x: np.exp(-0.5 * x ** 2) / np.sqrt(2 * np.pi)

	# Greeks
	gamma = norm_pdf(d1) / (spot * ivs * np.sqrt(dte))
	vanna = -norm_pdf(d1) * d2 / ivs
	charm = -norm_pdf(d1) * (d2 / (2 * dte) + risk_free / (ivs * np.sqrt(dte)))
	delta_call = norm_cdf(d1)
	delta_put = delta_call - 1
	theta = (
		-spot * norm_pdf(d1) * ivs / (2 * np.sqrt(dte))
		- risk_free * strikes * np.exp(-risk_free * dte) * norm_cdf(d2 if option_types == OptionType.CALL else -d2)
	)

	# Select delta by option type
	delta = np.where(option_types == OptionType.CALL, delta_call, delta_put)

	# IV computed is input IV (for now)
	iv_computed = ivs

	return gamma, vanna, charm, delta, theta, iv_computed

def enrich_chain(chain: StandardChain, risk_free: float = 0.01) -> EnrichedChain:
	spot = chain.spot
	contracts = chain.contracts
	current_date = chain.fetched_at
	n = len(contracts)
	strikes = np.array([c.strike for c in contracts])
	expiry_dates = [c.expiry for c in contracts]
	option_types = np.array([c.option_type for c in contracts])
	ivs = np.array([c.iv if c.iv is not None else 0.2 for c in contracts])

	gamma, vanna, charm, delta, theta, iv_computed = bs_greeks(
		spot, strikes, expiry_dates, option_types, ivs, risk_free, current_date
	)

	enriched_contracts = []
	for i, c in enumerate(contracts):
		enriched_contracts.append(EnrichedContract(
			ticker=c.ticker,
			expiry=c.expiry,
			strike=c.strike,
			option_type=c.option_type,
			is_0dte=c.is_0dte,
			is_spxw=c.is_spxw,
			volume=c.volume,
			open_interest=c.open_interest,
			iv_computed=float(iv_computed[i]),
			gamma=float(gamma[i]),
			vanna=float(vanna[i]),
			charm=float(charm[i]),
			delta=float(delta[i]),
			theta=float(theta[i]),
			oi_estimate=float(c.open_interest),  # Default, GEX engine will update
		))

	return EnrichedChain(
		ticker=chain.ticker,
		spot=spot,
		risk_free=risk_free,
		computed_at=current_date,
		mode=CalculationMode.A,  # Default, GEX engine will update
		contracts=enriched_contracts,
	)