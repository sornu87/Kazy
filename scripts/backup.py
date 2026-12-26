"""Encrypted backup and optional isolated restore rehearsal. No plaintext dump on host."""
import argparse
import importlib.util
from pathlib import Path
import uuid

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync", ROOT / "scripts/sync-ghcr.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--staging", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    agent = sync.Agent("staging" if args.staging else "development",
                       "kazy-staging" if args.staging else "kazy")
    meta = agent.backup("daily")
    if args.verify:
        target = "kazy_restore_" + uuid.uuid4().hex
        agent.db("createdb", "-U", sync.DB, target)
        try:
            agent.decrypt_dump(agent.directory / meta["file"], "--exit-on-error", "-U", sync.DB, "-d", target)
            agent.db("psql", "-U", sync.DB, "-d", target, "-v", "ON_ERROR_STOP=1", "-c",
                     "SELECT COUNT(*) FROM django_migrations; SELECT COUNT(*) FROM market_booking; SELECT COUNT(*) FROM market_notification;")
            print("Encrypted restore verified in temporary database")
        finally:
            agent.db("dropdb", "-U", sync.DB, target)


if __name__ == "__main__":
    main()
