from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "svo-benefits-api"
    environment: str = "local"
    log_level: str = "INFO"

    cors_origins: str = ""

    database_url: str
    benefits_docs_root: str = "/data/benefits"

    llm_provider: str = "proxyapi"  # proxyapi | openai | ollama

    proxyapi_api_key: str = "sk-6bTJBhZAuziKRDtILQ0p2j3k06lyagM6"
    proxyapi_model: str = "gpt-4o-mini"
    proxyapi_base_url: str = "https://api.proxyapi.ru/openai/v1"
    proxyapi_timeout_seconds: float = 60.0
    proxyapi_max_retries: int = 6
    proxyapi_retry_base_delay_seconds: float = 2.0
    proxyapi_request_interval_seconds: float = 1.0

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_timeout_seconds: float = 60.0
    openai_max_retries: int = 6
    openai_retry_base_delay_seconds: float = 2.0
    openai_request_interval_seconds: float = 1.0

    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "second_constantine/yandex-gpt-5-lite:8b"
    ollama_timeout_seconds: float = 120.0
    ollama_max_retries: int = 2
    ollama_retry_base_delay_seconds: float = 1.0
    ollama_request_interval_seconds: float = 0.0
    ollama_num_gpu: int = -1  # -1 means Ollama default
    ollama_num_ctx: int = 2048
    ollama_cpu_fallback_on_gpu_oom: bool = True

    ai_response_log_enabled: bool = True
    ai_response_log_dir: str = "logs/ai_responses"

    host: str = "0.0.0.0"
    port: int = 8000

    def cors_origins_list(self) -> list[str]:
        if not self.cors_origins.strip():
            return []
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
