"""Application settings, loaded once from the environment and `.env`.

Every tunable value lives here rather than being read with `os.getenv` at the
point of use, so configuration is validated at startup instead of failing
halfway through a request.
"""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for the FireRoute API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application ---
    app_name: str = "route-optimizer"
    app_version: str = "0.1.0"
    environment: str = Field(default="dev", description="dev | prod")
    api_prefix: str = "/api/v1"

    server_host: str = "0.0.0.0"
    server_port: int = 8080

    # --- Database ---
    # SQLAlchemy URL. MySQL in normal use; SQLite makes the project runnable
    # with no database server installed, without changing any other code.
    database_url: str = "mysql+pymysql://root:@localhost:3306/fireroute"
    db_pool_size: int = 10
    db_echo: bool = False
    db_create_tables: bool = True

    # Load the bundled fire stations into an empty database on startup.
    seed_sample_data: bool = False

    # --- Geocoding ---
    # Nominatim needs no API key, which keeps the project runnable out of the
    # box. Swap the provider for Google or Mapbox by setting GEOCODING_PROVIDER
    # and MAP_API_KEY; nothing outside the provider class changes.
    geocoding_provider: str = "nominatim"
    geocoding_base_url: str = "https://nominatim.openstreetmap.org"

    # Nominatim's usage policy requires a User-Agent identifying the app, with a
    # way to reach the operator. Put a real contact address here before any
    # deployment that generates meaningful traffic.
    geocoding_user_agent: str = "FireRoute/0.1"

    geocoding_timeout_seconds: float = 8.0
    geocoding_cache_ttl_seconds: int = 3600

    # Nominatim allows at most one request per second. The provider self-limits
    # so a burst of typing cannot get the deployment blocked.
    geocoding_min_interval_seconds: float = 1.0

    # Optional ISO 3166-1 alpha-2 bias, e.g. "in". Empty means worldwide.
    geocoding_country_codes: str = ""

    # --- Road routing (map geometry) ---
    # The graph search ranks stations; this provider supplies the real street
    # geometry for the one route that gets driven. Turning it off falls back to
    # the graph path, which still draws - just along the modelled grid.
    routing_enabled: bool = True
    routing_provider: str = "osrm"
    routing_base_url: str = "https://router.project-osrm.org"
    routing_profile: str = "driving"
    routing_timeout_seconds: float = 8.0
    routing_cache_ttl_seconds: int = 900
    routing_min_interval_seconds: float = 0.4

    map_api_key: str = ""

    # --- CORS ---
    cors_allowed_origins: str = "http://localhost:5173,http://localhost:3000"

    # Outside production, any loopback origin is allowed as well. Vite moves to
    # 5174 when 5173 is taken and the browser treats localhost and 127.0.0.1 as
    # different origins, so a fixed list turns a routine dev restart into a
    # preflight 400 that surfaces as "Network Error" with nothing in the log but
    # a rejected OPTIONS.
    cors_allow_loopback_in_dev: bool = True

    @field_validator("environment")
    @classmethod
    def _known_environment(cls, value: str) -> str:
        allowed = {"dev", "prod", "test"}
        if value not in allowed:
            raise ValueError(f"environment must be one of {sorted(allowed)}")
        return value

    @property
    def allowed_origins(self) -> list[str]:
        """CORS origins as a list, split from the comma-separated setting."""
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]

    @property
    def allowed_origin_regex(self) -> str | None:
        """Extra origins allowed by pattern, or None to allow none.

        Kept off in production, where every origin must be named explicitly.
        """
        if self.is_production or not self.cors_allow_loopback_in_dev:
            return None
        return r"http://(localhost|127\.0\.0\.1|\[::1\]):\d+"

    @property
    def is_production(self) -> bool:
        return self.environment == "prod"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Return the singleton settings instance.

    Cached so the `.env` file is parsed once per process, and so tests can
    clear the cache to inject a different configuration.
    """
    return Settings()


settings = get_settings()
