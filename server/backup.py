"""Create an online SQLite backup."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import os
import sqlite3
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('database', type=Path)
    args = parser.parse_args()
    database = args.database.resolve(strict=True)

    os.umask(0o077)
    folder = database.parent / 'backups'
    folder.mkdir(mode=0o700, exist_ok=True)
    target = folder / datetime.now(timezone.utc).strftime('%Y-%m-%d.sqlite')
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(target)) as destination:
            source.backup(destination)


if __name__ == '__main__':
    main()
