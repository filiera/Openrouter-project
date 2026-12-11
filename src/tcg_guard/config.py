"""Konfiguracja aplikacji ladowana z pliku .env (Pydantic Settings)."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Ustawienia srodowiskowe aplikacji."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_app_name: str = "tcg-guard"

    triage_models: str = "google/gemini-2.5-flash-lite,openai/gpt-4o-mini"
    extraction_models: str = "anthropic/claude-sonnet-4,openai/gpt-4o"

    database_url: str = "sqlite:///data/tcg.db"

    max_trade_imbalance_pct: float = 0.15
    high_value_review_threshold_pln: float = 200.0
    max_self_correction_attempts: int = 2
    llm_timeout_seconds: float = 30.0

    @property
    def triage_model_list(self) -> list[str]:
        return [m.strip() for m in self.triage_models.split(",") if m.strip()]

    @property
    def extraction_model_list(self) -> list[str]:
        return [m.strip() for m in self.extraction_models.split(",") if m.strip()]


settings = Settings()
