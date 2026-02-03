import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
from dotenv import load_dotenv

# Force load .env from the root
load_dotenv()

class Settings(BaseSettings):
    # Azure Configuration (Swapped logic as per diagnostic report)
    AZURE_CLIENT_ID: Optional[str] = None
    AZURE_TENANT_ID: Optional[str] = None
    AZURE_CLIENT_SECRET: Optional[str] = None
    AZURE_SUBSCRIPTION_ID: Optional[str] = None
    AZURE_RESOURCE_GROUP: Optional[str] = None
    AZURE_FACTORY_NAME: Optional[str] = None
    
    # Databricks Configuration
    DATABRICKS_HOST: Optional[str] = None
    DATABRICKS_TOKEN: Optional[str] = None
    DATABRICKS_CATALOG: Optional[str] = "main"
    
    # AI Configuration (Standard or Azure)
    OPENAI_API_KEY: Optional[str] = None
    AZURE_OPENAI_ENDPOINT: Optional[str] = None
    AZURE_OPENAI_API_VERSION: Optional[str] = "2023-12-01-preview"
    
    # Alerting Configuration
    TEAMS_WEBHOOK_URL: Optional[str] = None
    AZURE_OPENAI_AD_TOKEN: Optional[str] = None # Optional for Auth
    OPENAI_MODEL: str = "gpt-4-turbo-preview" # Default model
    AZURE_OPENAI_DEPLOYMENT: Optional[str] = None # Deployment name if using Azure
    
    # Database Configuration
    DATABASE_SERVER: str = "your-server.database.windows.net"
    DATABASE_NAME: str = "your-db"
    DATABASE_USER: str = "your-user"
    DATABASE_PASSWORD: str = "your-password"
    DATABASE_DRIVER: str = "ODBC Driver 18 for SQL Server"
    
    @property
    def DATABASE_URL(self) -> str:
        """Constructs the SQLAlchemy connection string for Azure SQL."""
        # Clean placeholders
        server = self.DATABASE_SERVER.strip()
        db = self.DATABASE_NAME.strip()
        user = self.DATABASE_USER.strip()
        pwd = self.DATABASE_PASSWORD.strip()
        
        # Dialect for MSSQL + pyodbc
        params = f"Driver={{{self.DATABASE_DRIVER}}};Server=tcp:{server},1433;Database={db};Uid={user};Pwd={pwd};Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
        import urllib
        params_quoted = urllib.parse.quote_plus(params)
        return f"mssql+pyodbc:///?odbc_connect={params_quoted}"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()

def validate_config():
    """
    Checks for mandatory variables and logs warnings if missing.
    Does not crash to support local development/mock mode.
    """
    mandatory = [
        "AZURE_CLIENT_ID", "AZURE_CLIENT_SECRET", "AZURE_TENANT_ID",
        "AZURE_SUBSCRIPTION_ID", "AZURE_RESOURCE_GROUP", "AZURE_FACTORY_NAME",
        "DATABRICKS_HOST", "DATABRICKS_TOKEN", "DATABRICKS_CATALOG",
        "OPENAI_API_KEY", "DATABASE_SERVER", "DATABASE_NAME"
    ]
    # Note: For Azure OpenAI, researchers also need endpoint.
    if settings.AZURE_OPENAI_ENDPOINT:
        print("🤖 Using Azure OpenAI Mode.")
    else:
        print("🤖 Using Standard OpenAI Mode.")
    
    missing = []
    placeholders = ["your_id_here", "your_secret_here", "your_tenant_here", "your_sub_here", "https://adb-xxx.azuredatabricks.net", "dapi_xxx", "sk-xxx"]
    
    # Strict Sanitization
    if settings.AZURE_OPENAI_ENDPOINT:
        endpoint = settings.AZURE_OPENAI_ENDPOINT.strip()
        if not endpoint.endswith("/"):
            endpoint += "/"
        settings.AZURE_OPENAI_ENDPOINT = endpoint

    for var in mandatory:
        val = getattr(settings, var)
        if isinstance(val, str):
            setattr(settings, var, val.strip('"').strip("'"))
        
        val = getattr(settings, var)
        if val is None or val in placeholders:
            missing.append(var)
    
    if missing:
        print(f"⚠️  WARNING: Missing internal configuration for: {', '.join(missing)}")
        print("🔧 System will operate in MOCK / LOCAL mode.")
    else:
        print("✅ Cloud Configuration loaded successfully.")
