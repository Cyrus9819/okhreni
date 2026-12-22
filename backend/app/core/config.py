from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./okhreni.db"
    secret_key: str = "dev-only-change-me"
    access_token_expire_minutes: int = 60
    admin_email: str = "admin@okhreni.local"
    admin_password: str = "ChangeMe123!"
    cors_origins: str = "http://localhost:5173"
    @property
    def cors_origin_list(self): return [x.strip() for x in self.cors_origins.split(",") if x.strip()]
settings = Settings()
