"""Application configuration and security constraints."""

from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str = "PMX to BPMN Converter"
    app_version: str = "1.0.0"
    max_upload_size_bytes: int = 20 * 1024 * 1024  # 20 MB
    allowed_extensions: tuple[str, ...] = (".pmx", ".xml")
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    default_task_width: float = 120.0
    default_task_height: float = 70.0
    default_event_size: float = 36.0
    default_gateway_size: float = 42.0


settings = Settings()
