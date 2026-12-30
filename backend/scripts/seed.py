"""Seed the food catalogue and the demo account (30 days of generated meals, see app/demo.py).

    python -m scripts.seed

Demo login: demo@nutrisnap.app / demo1234  (re-running replaces the demo user's meals)
"""
import asyncio

from app.db import close_client, ensure_indexes
from app.demo import EMAIL, PASSWORD, ensure_demo_user, reseed
from app.foods import seed_foods


async def main() -> None:
    await ensure_indexes()
    foods = await seed_foods()
    meals = await reseed(await ensure_demo_user())
    print(f"foods: {foods}; demo user {EMAIL} / {PASSWORD} with {meals} logged items")
    await close_client()


if __name__ == "__main__":
    asyncio.run(main())
