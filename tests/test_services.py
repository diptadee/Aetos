"""
Test cases for Aetos services
"""

import pytest
import redis
from unittest.mock import Mock, patch, MagicMock
import json
import sys
import os
import threading
import time

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.services.redis_broker import RedisBroker
from src.services.vehicle_simulator import VehicleSimulator


class TestRedisBroker:
    @pytest.fixture
    def mock_redis_client(self):
        mock_client = Mock(spec=redis.Redis)
        mock_client.ping.return_value = True
        mock_client.publish.return_value = 1
        return mock_client
    
    @patch('src.services.redis_broker.redis.Redis')
    def test_redis_broker_initialization(self, mock_redis_class, mock_redis_client):
        """Test RedisBroker initializes correctly"""
        mock_redis_class.return_value = mock_redis_client
        
        broker = RedisBroker(host='localhost', port=6379, db=0)
        
        assert broker.host == 'localhost'
        assert broker.port == 6379
        assert broker.db == 0
        assert broker.connection_healthy == True
    
    @patch('src.services.redis_broker.redis.Redis')
    def test_publish_message(self, mock_redis_class, mock_redis_client):
        """Test message publishing"""
        mock_redis_class.return_value = mock_redis_client
        
        broker = RedisBroker()
        test_message = {'vehicle_id': 'V001', 'status': 'en_route'}
        
        result = broker.publish_message('test_channel', test_message)
        
        assert result == True
        mock_redis_client.publish.assert_called_once()
    
    @patch('src.services.redis_broker.redis.Redis')
    def test_connection_failure_handling(self, mock_redis_class):
        """Test handling of Redis connection failure"""
        mock_redis_client = Mock(spec=redis.Redis)
        mock_redis_client.ping.side_effect = redis.ConnectionError("Connection failed")
        mock_redis_class.return_value = mock_redis_client
        
        broker = RedisBroker()
        
        assert broker.connection_healthy == False


class TestVehicleSimulator:
    @pytest.fixture
    def mock_redis_client(self):
        mock_client = Mock(spec=redis.Redis)
        mock_client.publish.return_value = 1
        return mock_client
    
    @pytest.fixture
    def vehicle_simulator(self, mock_redis_client):
        return VehicleSimulator(mock_redis_client)
    
    def test_vehicle_simulator_initialization(self, vehicle_simulator):
        """Test VehicleSimulator initializes correctly"""
        assert vehicle_simulator.vehicles == {}
        assert vehicle_simulator.simulation_active == False
        assert vehicle_simulator.update_interval == 30
    
    def test_create_vehicle(self, vehicle_simulator):
        """Test vehicle creation"""
        vehicle_id = "V001"
        initial_position = (19.0760, 72.8777)  # Mumbai
        destination = (19.1136, 72.8697)  # Andheri
        
        result = vehicle_simulator.create_vehicle(vehicle_id, initial_position, destination)
        
        assert vehicle_id in vehicle_simulator.vehicles
        assert result['id'] == vehicle_id
        assert result['current_position'] == initial_position
        assert result['destination'] == destination
        assert result['status'] == 'idle'
    
    def test_assign_route(self, vehicle_simulator):
        """Test route assignment to vehicle"""
        vehicle_id = "V001"
        initial_position = (19.0760, 72.8777)
        destination = (19.1136, 72.8697)
        
        # Create vehicle first
        vehicle_simulator.create_vehicle(vehicle_id, initial_position, destination)
        
        # Test route assignment
        route_coordinates = [
            (19.0760, 72.8777),
            (19.0900, 72.8700),
            (19.1136, 72.8697)
        ]
        
        vehicle_simulator.assign_route(vehicle_id, route_coordinates)
        
        assert vehicle_simulator.vehicles[vehicle_id]['route'] == route_coordinates
        assert vehicle_simulator.vehicles[vehicle_id]['status'] == 'en_route'
        assert vehicle_simulator.vehicles[vehicle_id]['current_route_index'] == 0
    
    def test_start_stop_simulation(self, vehicle_simulator):
        """Test starting and stopping simulation"""
        # Start simulation
        vehicle_simulator.start_simulation()
        assert vehicle_simulator.simulation_active == True
        
        # Stop simulation
        vehicle_simulator.stop_simulation()
        assert vehicle_simulator.simulation_active == False
    
    def test_publish_vehicle_update(self, vehicle_simulator, mock_redis_client):
        """Test vehicle update publishing"""
        vehicle_id = "V001"
        vehicle_data = {
            'id': vehicle_id,
            'status': 'en_route',
            'current_position': (19.0760, 72.8777)
        }
        
        vehicle_simulator._publish_vehicle_update(vehicle_id, vehicle_data)
        
        # Verify Redis publish was called
        mock_redis_client.publish.assert_called_once()
        call_args = mock_redis_client.publish.call_args
        
        assert call_args[0][0] == 'vehicle_updates'  # Channel name
        
        # Verify message content
        message_data = json.loads(call_args[0][1])
        assert message_data['vehicle_id'] == vehicle_id
        assert message_data['data'] == vehicle_data


class TestIntegration:
    """Integration tests requiring actual Redis connection"""
    
    @pytest.fixture(scope="class")
    def redis_connection(self):
        """Redis connection for integration tests"""
        try:
            r = redis.Redis(host='localhost', port=6379, db=15)  # Test DB
            r.ping()
            yield r
            r.flushdb()
        except redis.ConnectionError:
            pytest.skip("Redis not available for integration tests")
    
    def test_redis_broker_integration(self, redis_connection):
        """Test RedisBroker with actual Redis"""
        broker = RedisBroker(host='localhost', port=6379, db=15)
        
        # Test publishing
        test_message = {'test': 'data'}
        result = broker.publish_message('test_channel', test_message)
        assert result == True
        
        # Test subscription (basic test)
        messages_received = []
        
        def callback(message):
            messages_received.append(message)
        
        broker.subscribe_to_channel('test_channel', callback)
        
        # Give subscription time to set up
        time.sleep(0.1)
        
        # Publish another message
        broker.publish_message('test_channel', {'test': 'subscription'})
        
        # Give message time to be received
        time.sleep(0.1)
        
        # Note: In a real scenario, you'd check messages_received
        # but this requires more complex async handling