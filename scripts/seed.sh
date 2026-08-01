#!/bin/bash
set -e

echo "Seeding test users (idempotent)..."
PYTHONPATH=. python -c "import asyncio; from src.auth.seed import seed_users; asyncio.run(seed_users())"
echo "Done. See README for the seed credentials."
