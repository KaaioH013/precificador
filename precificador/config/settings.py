from functools import lru_cache
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Precificador API"
    app_env: str = "dev"
    data_source: str = "mock"
    sqlite_path: str = "database/pricing.db"

    sqlserver_host: str = "localhost"
    sqlserver_port: int = 1433
    sqlserver_database: str = "ERP"
    sqlserver_username: str = "sa"
    sqlserver_password: str = ""
    sqlserver_driver: str = "ODBC Driver 17 for SQL Server"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)

    @staticmethod
    def _odbc_escape(value: str | int) -> str:
        text = str(value).replace("}", "}}")
        return "{" + text + "}"

    @property
    def sqlserver_connection_string(self) -> str:
        odbc_str = (
            f"DRIVER={self._odbc_escape(self.sqlserver_driver)};"
            f"SERVER={self._odbc_escape(f'{self.sqlserver_host},{self.sqlserver_port}')};"
            f"DATABASE={self._odbc_escape(self.sqlserver_database)};"
            f"UID={self._odbc_escape(self.sqlserver_username)};"
            f"PWD={self._odbc_escape(self.sqlserver_password)};"
            "TrustServerCertificate=yes;"
        )
        return f"mssql+pyodbc:///?odbc_connect={quote_plus(odbc_str)}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
