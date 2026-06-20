"""CLI: tworzy nowego klienta API i drukuje wygenerowany klucz.

Użycie:
    python scripts/create_client.py --name gitapi
    docker compose exec soundapi python scripts/create_client.py --name gitapi
"""
import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.auth import generate_api_key
from app.db import get_sync_session
from app.db_models import ApiClient

parser = argparse.ArgumentParser(description="Utwórz klienta soundapi i wygeneruj API key.")
parser.add_argument("--name", required=True, help="Nazwa klienta (np. gitapi)")
args = parser.parse_args()

raw_key, hashed = generate_api_key()

with get_sync_session() as db:
    client = ApiClient(name=args.name, api_key_hash=hashed)
    db.add(client)
    db.commit()

print(f"Klient '{args.name}' utworzony.")
print(f"API key (zachowaj, nie da się odtworzyć): {raw_key}")
