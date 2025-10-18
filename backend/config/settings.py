from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Optional
from pydantic import Field



class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)
    # Application
    app_name: str = "GitHub Knowledge Graph"
    app_version: str = "1.0.0"
    debug: bool = True
    environment: str = "development"
    
    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    
    # MongoDB
    mongodb_url: str
    mongodb_db_name: str = "github_knowledge_graph"
    
    # JWT - Use Field(...) to mark as required
    jwt_secret_key: str = Field(..., min_length=32, description="JWT secret key for token signing")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    
    # GitHub OAuth App
    github_client_id: str = ""
    github_client_secret: str = ""
    github_redirect_uri: str = "http://localhost:8000/api/github/callback"
    
    # GitHub App (optional - for advanced features)
    github_app_id: Optional[str] = None
    github_private_key: Optional[str] = None
    
    # GitHub API
    github_api_url: str = "https://api.github.com"
    github_user_agent: str = "github-knowledge-graph"
    
    # Frontend
    frontend_url: str = "http://localhost:5173"
    
    # CORS
    allowed_origins: str = "http://localhost:3000,http://localhost:5173"
    
    # Logging
    log_level: str = "INFO"
    
    


settings = Settings(mongodb_url="",jwt_secret_key="")