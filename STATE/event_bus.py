"""
GEXEventBus: Typed async Redis pub/sub event bus for GEX system events.
"""
import aioredis
import asyncio
from typing import Callable, Awaitable, Any
from pydantic import BaseModel

REDIS_PUBSUB_URL = "redis://localhost:6379/1"  # TODO: import from settings

class GEXEventBus:
	"""Typed async Redis pub/sub event bus for GEX system events."""
	def __init__(self, redis_url: str = REDIS_PUBSUB_URL):
		self.redis_url = redis_url
		self.redis: aioredis.Redis = None
		self.pubsub = None
		self._tasks = {}

	async def connect(self):
		if not self.redis:
			self.redis = await aioredis.from_url(self.redis_url, decode_responses=True)

	async def close(self):
		if self.pubsub:
			await self.pubsub.close()
			self.pubsub = None
		if self.redis:
			await self.redis.close()
			self.redis = None

	async def publish(self, channel: str, event: BaseModel) -> None:
		await self.connect()
		await self.redis.publish(channel, event.model_dump_json())

	async def subscribe(self, channel: str, handler: Callable[[dict], Awaitable[None]]) -> None:
		await self.connect()
		if not self.pubsub:
			self.pubsub = self.redis.pubsub()
		await self.pubsub.subscribe(channel)
		async def _listen():
			async for msg in self.pubsub.listen():
				if msg['type'] == 'message' and msg['channel'] == channel:
					try:
						data = msg['data']
						if isinstance(data, str):
							import json
							data = json.loads(data)
						await handler(data)
					except Exception:
						continue
		task = asyncio.create_task(_listen())
		self._tasks[channel] = task

	async def subscribe_pattern(self, pattern: str, handler: Callable[[str, dict], Awaitable[None]]) -> None:
		await self.connect()
		if not self.pubsub:
			self.pubsub = self.redis.pubsub()
		await self.pubsub.psubscribe(pattern)
		async def _listen():
			async for msg in self.pubsub.listen():
				if msg['type'] == 'pmessage' and msg['pattern'] == pattern:
					try:
						data = msg['data']
						channel = msg['channel']
						if isinstance(data, str):
							import json
							data = json.loads(data)
						await handler(channel, data)
					except Exception:
						continue
		task = asyncio.create_task(_listen())
		self._tasks[pattern] = task

	async def unsubscribe(self, channel: str) -> None:
		if self.pubsub:
			await self.pubsub.unsubscribe(channel)
			task = self._tasks.pop(channel, None)
			if task:
				task.cancel()
