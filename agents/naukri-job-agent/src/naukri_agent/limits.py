"""Hard apply limits, enforced in code before every apply click."""
from __future__ import annotations

import asyncio
import random
import time

from .config import Policy
from .store import Store


def can_apply(store: Store, policy: Policy) -> bool:
    return store.applies_today() < policy.max_applies_per_day


async def pace(store: Store, policy: Policy) -> None:
    wait = policy.min_seconds_between_applies + random.uniform(0, 30) - (time.time() - store.last_apply_ts())
    if wait > 0:
        await asyncio.sleep(wait)
