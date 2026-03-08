"""
GEXPostgresClient: Asyncpg-based append-only Postgres client for GEX state logging and analytics.
"""
import asyncpg
from typing import Optional
from datetime import datetime
from schemas.data_contracts import (
	GEXState, TradeJournalEntry, Alert, ProviderStatus
)

POSTGRES_DSN = "postgresql://gex:gex@localhost:5432/gex"  # TODO: import from settings

class GEXPostgresClient:
	"""Asyncpg-based append-only Postgres client for GEX state logging and analytics."""
	def __init__(self, dsn: str = POSTGRES_DSN):
		self.dsn = dsn
		self.pool: Optional[asyncpg.Pool] = None

	async def connect(self):
		if not self.pool:
			self.pool = await asyncpg.create_pool(dsn=self.dsn, min_size=2, max_size=10)

	async def close(self):
		if self.pool:
			await self.pool.close()
			self.pool = None

	# ── GEX Logging ─────────────────────────────────────────────
	async def log_gex_state(self, state: GEXState) -> None:
		await self.connect()
		fields = state.model_dump()
		columns = ', '.join(fields.keys())
		values = ', '.join(f'${i+1}' for i in range(len(fields)))
		sql = f"INSERT INTO gex_log ({columns}) VALUES ({values})"
		async with self.pool.acquire() as conn:
			await conn.execute(sql, *fields.values())

	async def log_flip_pressure(self, ticker: str, undamped: float, published: float, was_published: bool, pressure: str) -> None:
		await self.connect()
		sql = """
		INSERT INTO flip_pressure_log (ticker, undamped_flip, published_flip, was_published, pressure, logged_at)
		VALUES ($1, $2, $3, $4, $5, NOW())
		"""
		async with self.pool.acquire() as conn:
			await conn.execute(sql, ticker, undamped, published, was_published, pressure)

	# ── Trade Journal ──────────────────────────────────────────
	async def log_trade_entry(self, entry: TradeJournalEntry) -> int:
		await self.connect()
		fields = entry.model_dump()
		columns = ', '.join(fields.keys())
		values = ', '.join(f'${i+1}' for i in range(len(fields)))
		sql = f"INSERT INTO trade_journal ({columns}) VALUES ({values}) RETURNING id"
		async with self.pool.acquire() as conn:
			row = await conn.fetchrow(sql, *fields.values())
			return row['id']

	async def update_trade_exit(self, trade_id: int, exit_price: float, exit_at: datetime) -> None:
		await self.connect()
		sql = """
		UPDATE trade_journal SET exit_price=$1, exit_at=$2,
			pnl=(exit_price-entry_price),
			hold_minutes=EXTRACT(MINUTE FROM ($2-timestamp))
		WHERE id=$3
		"""
		async with self.pool.acquire() as conn:
			await conn.execute(sql, exit_price, exit_at, trade_id)

	# ── Alerts + Events ───────────────────────────────────────
	async def log_alert(self, alert: Alert) -> None:
		await self.connect()
		fields = alert.model_dump()
		columns = ', '.join(fields.keys())
		values = ', '.join(f'${i+1}' for i in range(len(fields)))
		sql = f"INSERT INTO alert_history ({columns}) VALUES ({values})"
		async with self.pool.acquire() as conn:
			await conn.execute(sql, *fields.values())

	async def log_provider_event(self, event_type: str, from_p: Optional[str], to_p: Optional[str], reason: str, rate: int) -> None:
		await self.connect()
		sql = """
		INSERT INTO provider_event_log (event_type, from_provider, to_provider, reason, rate, logged_at)
		VALUES ($1, $2, $3, $4, $5, NOW())
		"""
		async with self.pool.acquire() as conn:
			await conn.execute(sql, event_type, from_p, to_p, reason, rate)

	# ── Analytics Queries (read-only) ─────────────────────────
	async def get_gex_history(self, ticker: str, from_dt: datetime, to_dt: datetime) -> list[dict]:
		await self.connect()
		sql = """
		SELECT * FROM gex_log WHERE ticker=$1 AND recorded_at BETWEEN $2 AND $3 ORDER BY recorded_at ASC
		"""
		async with self.pool.acquire() as conn:
			rows = await conn.fetch(sql, ticker, from_dt, to_dt)
			return [dict(r) for r in rows]

	async def get_journal_entries(self, filters: dict) -> list[dict]:
		await self.connect()
		base = "SELECT * FROM trade_journal WHERE 1=1"
		params = []
		idx = 1
		for k, v in filters.items():
			base += f" AND {k}=${idx}"
			params.append(v)
			idx += 1
		base += " ORDER BY timestamp ASC"
		async with self.pool.acquire() as conn:
			rows = await conn.fetch(base, *params)
			return [dict(r) for r in rows]

	async def get_journal_stats(self, filters: dict) -> dict:
		await self.connect()
		base = "SELECT COUNT(*) as total, SUM(pnl) as total_pnl, AVG(pnl) as avg_pnl, "
		base += "COUNT(*) FILTER (WHERE pnl > 0)::float / NULLIF(COUNT(*),0) as win_rate "
		base += "FROM trade_journal WHERE 1=1"
		params = []
		idx = 1
		for k, v in filters.items():
			base += f" AND {k}=${idx}"
			params.append(v)
			idx += 1
		async with self.pool.acquire() as conn:
			row = await conn.fetchrow(base, *params)
			return dict(row) if row else {}

	async def get_backtest_sessions(self, ticker: str, date: str) -> list[dict]:
		await self.connect()
		sql = """
		SELECT * FROM gex_log WHERE ticker=$1 AND DATE(recorded_at)=$2 ORDER BY recorded_at ASC
		"""
		async with self.pool.acquire() as conn:
			rows = await conn.fetch(sql, ticker, date)
			return [dict(r) for r in rows]

	async def log_session_summary(self, summary: dict) -> None:
		await self.connect()
		columns = ', '.join(summary.keys())
		values = ', '.join(f'${i+1}' for i in range(len(summary)))
		sql = f"INSERT INTO session_log ({columns}) VALUES ({values})"
		async with self.pool.acquire() as conn:
			await conn.execute(sql, *summary.values())
