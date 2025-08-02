"""
Configuration management for Aetos system
"""

import os
from typing import Optional
from dotenv import load_dotenv
from pydantic import BaseSettings, Field


load_dotenv()


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Mappls (MapmyIndia) API
    mappls_api_key: str = Field(..., env='MAPPLS_API_KEY')
    mappls_client_id: str = Field(..., env='MAPPLS_CLIENT_ID')
    mappls_client_secret: str = Field(..., env='MAPPLS_CLIENT_SECRET')
    
    # Hugging Face API
    huggingface_api_key: str = Field(default="", env='HUGGINGFACE_API_KEY')
    huggingface_model: str = Field(default="microsoft/DialoGPT-medium", env='HUGGINGFACE_MODEL')
    
    # Demo mode
    demo_mode: bool = Field(default=False, env='DEMO_MODE')
    
    # Redis Configuration
    redis_host: str = Field(default='localhost', env='REDIS_HOST')
    redis_port: int = Field(default=6379, env='REDIS_PORT')
    redis_db: int = Field(default=0, env='REDIS_DB')
    
    # Application Settings
    log_level: str = Field(default='INFO', env='LOG_LEVEL')
    simulation_update_interval: int = Field(default=30, env='SIMULATION_UPDATE_INTERVAL')
    max_vehicles: int = Field(default=20, env='MAX_VEHICLES')
    
    # Mumbai Metropolitan Region Bounds
    mmr_north_lat: float = Field(default=19.3, env='MMR_NORTH_LAT')
    mmr_south_lat: float = Field(default=18.9, env='MMR_SOUTH_LAT')
    mmr_east_lon: float = Field(default=73.1, env='MMR_EAST_LON')
    mmr_west_lon: float = Field(default=72.7, env='MMR_WEST_LON')
    
    # Dashboard Configuration
    dashboard_port: int = Field(default=8501, env='DASHBOARD_PORT')
    dashboard_host: str = Field(default='0.0.0.0', env='DASHBOARD_HOST')
    
    # Performance Settings
    api_rate_limit_per_minute: int = Field(default=1000, env='API_RATE_LIMIT_PER_MINUTE')
    route_cache_ttl_seconds: int = Field(default=300, env='ROUTE_CACHE_TTL_SECONDS')
    vehicle_position_cache_ttl_seconds: int = Field(default=60, env='VEHICLE_POSITION_CACHE_TTL_SECONDS')
    
    class Config:
        env_file = '.env'
        case_sensitive = False


# Global settings instance
settings = Settings()


def get_mmr_bounds() -> dict:
    """Get Mumbai Metropolitan Region geographical bounds"""
    return {
        'north': settings.mmr_north_lat,
        'south': settings.mmr_south_lat,
        'east': settings.mmr_east_lon,
        'west': settings.mmr_west_lon
    }


def validate_coordinates(lat: float, lon: float) -> bool:
    """Validate if coordinates are within MMR bounds"""
    bounds = get_mmr_bounds()
    return (bounds['south'] <= lat <= bounds['north'] and 
            bounds['west'] <= lon <= bounds['east'])