"""Create a clean SQLite schema for browser tests without external services."""

from app import models  # noqa: F401  (register all ORM tables)
from app.db.session import Base, engine


def main() -> None:
    Base.metadata.create_all(engine)
    print("Browser-test schema is ready.")


if __name__ == "__main__":
    main()
