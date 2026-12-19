"""Configuration from environment variables. No secrets are ever hard-coded."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    github_app_id: str = ""
    github_app_private_key_pem: str = ""
    github_webhook_secret: str = ""
    github_oauth_client_id: str = ""
    github_oauth_client_secret: str = ""
    amw_api_base: str = "https://api.agentmiddleware.dev"
    amw_api_key: str = ""
    # Path on the AMW API that authorizes one action. Configurable because it
    # MUST be confirmed against the live AMW v1.3.0 API before production use.
    amw_authorize_path: str = "/v1/actions/authorize"
    host: str = "0.0.0.0"
    port: int = 8080
    delivery_store_path: str = "deliveries.sqlite3"

    @classmethod
    def from_env(cls) -> "Config":
        key_pem = os.environ.get("GITHUB_APP_PRIVATE_KEY_PEM", "")
        key_path = os.environ.get("GITHUB_APP_PRIVATE_KEY_PATH", "")
        if not key_pem and key_path:
            with open(key_path, "r", encoding="utf-8") as fh:
                key_pem = fh.read()
        return cls(
            github_app_id=os.environ.get("GITHUB_APP_ID", ""),
            github_app_private_key_pem=key_pem,
            github_webhook_secret=os.environ.get("GITHUB_WEBHOOK_SECRET", ""),
            github_oauth_client_id=os.environ.get("GITHUB_OAUTH_CLIENT_ID", ""),
            github_oauth_client_secret=os.environ.get("GITHUB_OAUTH_CLIENT_SECRET", ""),
            amw_api_base=os.environ.get("AMW_API_BASE", "https://api.agentmiddleware.dev").rstrip("/"),
            amw_api_key=os.environ.get("AMW_API_KEY", ""),
            amw_authorize_path=os.environ.get("AMW_AUTHORIZE_PATH", "/v1/actions/authorize"),
            host=os.environ.get("HOST", "0.0.0.0"),
            port=int(os.environ.get("PORT", "8080")),
            delivery_store_path=os.environ.get("DELIVERY_STORE_PATH", "deliveries.sqlite3"),
        )

    def missing_for_github_app(self) -> list[str]:
        missing = []
        if not self.github_app_id:
            missing.append("GITHUB_APP_ID")
        if not self.github_app_private_key_pem:
            missing.append("GITHUB_APP_PRIVATE_KEY_PEM/PATH")
        return missing
