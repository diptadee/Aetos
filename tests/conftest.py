"""
Pytest configuration and shared fixtures
"""

import pytest
import redis
import os
import sys
from unittest.mock import Mock

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from config.config import Settings


@pytest.fixture(scope="session")
def test_settings():
    """Test settings with environment overrides"""
    return Settings(
        here_api_key="test_api_key",
        redis_host="localhost",
        redis_port=6379,
        redis_db=15,  # Use separate DB for testing
        log_level="DEBUG",
        simulation_update_interval=1,  # Faster updates for testing
    )


@pytest.fixture
def mock_redis():
    """Mock Redis client for unit tests"""
    mock_client = Mock(spec=redis.Redis)
    mock_client.ping.return_value = True
    mock_client.publish.return_value = 1
    mock_client.get.return_value = None
    mock_client.set.return_value = True
    mock_client.keys.return_value = []
    return mock_client


@pytest.fixture(scope="session")
def redis_server():
    """Real Redis connection for integration tests"""
    try:
        client = redis.Redis(host='localhost', port=6379, db=15)
        client.ping()
        yield client
        # Cleanup
        client.flushdb()
    except redis.ConnectionError:
        pytest.skip("Redis server not available")


@pytest.fixture
def sample_vehicle_data():
    """Sample vehicle data for testing"""
    return {
        'id': 'V001',
        'current_position': (19.0760, 72.8777),
        'destination': (19.1136, 72.8697),
        'status': 'en_route',
        'route': [
            (19.0760, 72.8777),
            (19.0900, 72.8700),
            (19.1136, 72.8697)
        ],
        'current_route_index': 1,
        'speed_kmh': 35,
        'estimated_arrival': '2025-08-01T15:30:00'
    }


@pytest.fixture
def sample_traffic_incident():
    """Sample traffic incident data for testing"""
    return {
        'id': 'INC001',
        'type': 'accident',
        'location': (19.0856, 72.8745),
        'severity': 'high',
        'description': 'Multi-vehicle accident on Western Express Highway',
        'estimated_delay_minutes': 45,
        'affected_area': {
            'center': (19.0856, 72.8745),
            'radius_km': 2
        },
        'timestamp': '2025-08-01T14:15:00'
    }


@pytest.fixture
def mumbai_coordinates():
    """Common Mumbai coordinates for testing"""
    return {
        'mumbai_central': (19.0760, 72.8777),
        'andheri': (19.1136, 72.8697),
        'bandra': (19.0544, 72.8406),
        'worli': (19.0176, 72.8162),
        'thane': (19.2183, 72.9781)
    }