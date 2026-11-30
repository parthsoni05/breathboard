from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SQLite for local development; set to the Supabase Postgres URL in production,
    # e.g. postgresql+psycopg://postgres.<ref>:<password>@<host>:6543/postgres
    database_url: str = "sqlite:///./aqi.db"

    # Shared secret the ESP32 sends in the X-Device-Key header.
    device_api_key: str = "change-me"

    # Comma-separated list of frontend origins allowed by CORS.
    cors_origins: str = "http://localhost:5173"

    # A device is "online" if it uploaded within this many seconds.
    online_threshold_s: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
