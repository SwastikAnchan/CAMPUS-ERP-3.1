from secrets import token_urlsafe
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    PROJECT_NAME: str = "NMAM Institute of Technology, Nitte | CampusERP"
    API_V1_STR: str = "/api/v1"
    DATABASE_URL: str = (
        "mysql+pymysql://campus_erp@127.0.0.1:3306/campus_erp?charset=utf8mb4"
    )
    SECRET_KEY: str = Field(default_factory=lambda: token_urlsafe(48), min_length=32)
    APP_ENV: Literal["development", "production"] = "development"
    ALGORITHM: Literal["HS256"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=240, ge=1, le=1440)
    BACKEND_CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    )
    EMAIL_TRANSPORT: Literal["smtp", "console", "test", "gmail_self"] = "console"
    ADMIN_TOTP: dict[str, str] = {}
    SMTP_HOST: str = ""
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = Field(default="", repr=False)
    SMTP_FROM: str = "campuserp@example.edu"
    SMTP_USE_TLS: bool = True

    @property
    def allowed_origins(self):
        return [
            origin.strip()
            for origin in self.BACKEND_CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    @model_validator(mode="after")
    def check_deployment(self):
        import re

        for key in self.ADMIN_TOTP.values():
            if not re.fullmatch(r"[A-Z2-7]{32}", key):
                raise ValueError(
                    "Use a 32-character uppercase Base32 TOTP secret for each account"
                )
        dialect = make_url(self.DATABASE_URL).get_backend_name()
        if dialect not in {"mysql", "sqlite"}:
            raise ValueError(
                "Use a MySQL DATABASE_URL or an explicit SQLite test database."
            )
        if self.EMAIL_TRANSPORT == "gmail_self":
            self.SMTP_USER = self.SMTP_USER.strip().lower()
            self.SMTP_PASSWORD = self.SMTP_PASSWORD.replace(" ", "")
            if not re.fullmatch(r"[a-z0-9][a-z0-9.]*@gmail\.com", self.SMTP_USER, re.ASCII):
                raise ValueError("gmail_self needs one personal Gmail address in SMTP_USER.")
            if not re.fullmatch(r"[a-zA-Z0-9]{16}", self.SMTP_PASSWORD):
                raise ValueError("gmail_self requires a 16-character Google App Password.")
            self.SMTP_HOST = "smtp.gmail.com"
            self.SMTP_PORT = 587
            self.SMTP_FROM = self.SMTP_USER
            self.SMTP_USE_TLS = True
        if self.APP_ENV == "production":
            if (
                dialect != "mysql"
                or "SECRET_KEY" not in self.model_fields_set
                or "*" in self.allowed_origins
            ):
                raise ValueError(
                    "Production requires MySQL, a persistent SECRET_KEY, and explicit CORS origins."
                )
            if (
                self.EMAIL_TRANSPORT != "smtp"
                or not self.SMTP_HOST
                or not self.SMTP_USE_TLS
            ):
                raise ValueError("Production requires an SMTP host and TLS.")
        return self

    model_config = SettingsConfigDict(
        hide_input_in_errors=True, env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


settings = Settings()
