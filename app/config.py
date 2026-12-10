"""Settings read from environment variables (never hard-coded secrets)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    # Hosted databases (Neon, Supabase...) hand out one URL such as
    # postgresql://user:pass@host/db?sslmode=require. If DATABASE_URL is
    # set it wins over the separate DB_* values.
    database_url: str | None = None

    @property
    def conninfo(self) -> str:
        """Connection string in the format psycopg expects.

        connect_timeout makes a dead database fail fast (2 s) instead of
        hanging, which keeps GET /health responsive.
        """
        if self.database_url:
            return self.database_url
        return (
            f"host={self.db_host} port={self.db_port} dbname={self.db_name} "
            f"user={self.db_user} password={self.db_password} connect_timeout=2"
        )


def load_settings() -> Settings:
    """Build Settings from the environment, with local-development defaults.

    The defaults match .env.example and are only good for a laptop; in any
    real environment every value comes from the environment instead.
    """
    return Settings(
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.getenv("DB_NAME", "wiremit"),
        db_user=os.getenv("DB_USER", "wiremit"),
        db_password=os.getenv("DB_PASSWORD", "wiremit"),
        database_url=os.getenv("DATABASE_URL") or None,
    )
