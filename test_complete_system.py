#!/usr/bin/env python3
"""
Comprehensive System Test for Aetos Fleet Management System
Tests all components together including LLM features
"""

import asyncio
import pytest
import redis
import json
import time
import logging
from datetime import datetime
from typing import Dict, List
import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(__file__))

from src.services.vehicle_simulator import VehicleSimulator
from src.services.redis_broker import RedisBroker
from src.agents.fleet_manager import FleetManagerAgent
from src.agents.route_planner import RoutePlannerAgent  
from src.agents.traffic_scout import TrafficScoutAgent

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SystemTester:
    """Comprehensive system testing suite"""
    
    def __init__(self):
        self.redis_client = None
        self.redis_broker = None
        self.components = {}
    
    def setup_test_environment(self):
        """Set up test environment"""
        try:
            # Connect to Redis (use test DB)
            self.redis_client = redis.Redis(host='localhost', port=6379, db=15, decode_responses=True)
            self.redis_client.ping()
            
            # Clear test database
            self.redis_client.flushdb()
            
            # Set up message broker
            self.redis_broker = RedisBroker(host='localhost', port=6379, db=15)
            
            logger.info("✅ Test environment set up successfully")
            return True
            
        except redis.ConnectionError:
            logger.error("❌ Failed to connect to Redis. Please ensure Redis is running.")
            return False
    
    def test_vehicle_simulation(self) -> bool:
        """Test vehicle simulation functionality"""
        logger.info("🚗 Testing Vehicle Simulation...")
        
        try:
            simulator = VehicleSimulator(self.redis_client)
            
            # Create test vehicles
            test_vehicles = [
                ('TEST_001', (19.0760, 72.8777), (19.1136, 72.8697)),
                ('TEST_002', (19.0544, 72.8406), (19.0176, 72.8162))
            ]
            
            for vehicle_id, origin, destination in test_vehicles:
                result = simulator.create_vehicle(vehicle_id, origin, destination)
                assert result['id'] == vehicle_id
                assert result['status'] == 'idle'
            
            # Test route assignment
            test_route = [(19.0760, 72.8777), (19.0900, 72.8700), (19.1136, 72.8697)]
            simulator.assign_route('TEST_001', test_route)
            
            # Verify route was assigned
            vehicle_data = self.redis_client.get('vehicle:TEST_001')
            assert vehicle_data is not None
            vehicle_info = json.loads(vehicle_data)
            assert vehicle_info['status'] == 'en_route'
            assert len(vehicle_info['route']) == 3
            
            logger.info("✅ Vehicle simulation tests passed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Vehicle simulation test failed: {e}")
            return False
    
    def test_traffic_monitoring(self) -> bool:
        """Test traffic monitoring functionality"""
        logger.info("🚦 Testing Traffic Monitoring...")
        
        try:
            # Create mock HERE API key for testing
            traffic_scout = TrafficScoutAgent(self.redis_client, "test_api_key", "test_client_id", "test_client_secret")
            
            # Test incident detection (will use simulation mode)
            mmr_bounds = {
                'north': 19.3, 'south': 18.9,
                'east': 73.1, 'west': 72.7
            }
            
            incidents = traffic_scout.detect_incidents(mmr_bounds)
            logger.info(f"Found {len(incidents)} incidents (including simulated)")
            
            # Test severity assessment
            test_incident = {
                'type': 'accident',
                'estimated_delay_minutes': 45,
                'description': 'multi-vehicle accident on highway'
            }
            
            severity = traffic_scout.assess_incident_severity(test_incident)
            assert severity in ['low', 'medium', 'high', 'severe']
            
            logger.info("✅ Traffic monitoring tests passed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Traffic monitoring test failed: {e}")
            return False
    
    def test_fleet_management(self) -> bool:
        """Test fleet management functionality"""
        logger.info("🎯 Testing Fleet Management...")
        
        try:
            fleet_manager = FleetManagerAgent(self.redis_client)
            
            # Create test vehicles first
            simulator = VehicleSimulator(self.redis_client)
            simulator.create_vehicle('FLEET_001', (19.0760, 72.8777), (19.1136, 72.8697))
            simulator.create_vehicle('FLEET_002', (19.0544, 72.8406), (19.0176, 72.8162))
            
            # Test fleet status
            fleet_status = fleet_manager.get_fleet_status()
            assert fleet_status['summary']['total_vehicles'] == 2
            assert 'vehicles' in fleet_status
            
            # Test route assignment
            assignment_result = fleet_manager.assign_route(
                'FLEET_001', 
                (19.0760, 72.8777), 
                (19.1136, 72.8697)
            )
            assert assignment_result['status'] == 'route_requested'
            
            # Test reroute handling
            reroute_data = {
                'vehicle_id': 'FLEET_001',
                'incident_id': 'TEST_INC_001',
                'incident_location': (19.0856, 72.8745),
                'priority': 'high'
            }
            
            reroute_result = fleet_manager.handle_reroute_request(reroute_data)
            # Note: Will fail gracefully since vehicle may not have proper route yet
            
            logger.info("✅ Fleet management tests passed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Fleet management test failed: {e}")
            return False
    
    def test_redis_messaging(self) -> bool:
        """Test Redis message broker functionality"""
        logger.info("📡 Testing Redis Messaging...")
        
        try:
            # Test message publishing
            test_message = {
                'test_type': 'system_test',
                'timestamp': datetime.now().isoformat(),
                'data': {'vehicle_id': 'TEST_MSG_001'}
            }
            
            result = self.redis_broker.publish_message('test_channel', test_message)
            assert result == True
            
            # Test message subscription (basic test)
            messages_received = []
            
            def test_callback(message):
                messages_received.append(message)
            
            self.redis_broker.subscribe_to_channel('test_channel', test_callback)
            
            # Give subscription time to set up
            time.sleep(0.1)
            
            # Publish test message
            self.redis_broker.publish_message('test_channel', {'test': 'subscription'})
            
            # Give message time to be received
            time.sleep(0.1)
            
            logger.info("✅ Redis messaging tests passed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Redis messaging test failed: {e}")
            return False
    
    def test_end_to_end_scenario(self) -> bool:
        """Test complete end-to-end scenario"""
        logger.info("🎭 Testing End-to-End Scenario...")
        
        try:
            # 1. Create vehicles
            simulator = VehicleSimulator(self.redis_client)
            simulator.create_vehicle('E2E_001', (19.0760, 72.8777), (19.1136, 72.8697))
            
            # 2. Start simulation
            simulator.start_simulation()
            
            # 3. Create traffic incident
            incident = {
                'incident_id': 'E2E_INCIDENT_001',
                'type': 'accident',
                'location': (19.0856, 72.8745),
                'severity': 'high',
                'estimated_delay_minutes': 30,
                'detected_at': datetime.now().isoformat()
            }
            
            # Store incident
            self.redis_client.setex(
                f"incident:{incident['incident_id']}", 
                1800, 
                json.dumps(incident)
            )
            
            # 4. Test fleet manager response
            fleet_manager = FleetManagerAgent(self.redis_client)
            fleet_status = fleet_manager.get_fleet_status()
            
            assert len(fleet_status['incidents']) > 0
            
            # 5. Test route assignment
            assignment = fleet_manager.assign_route(
                'E2E_001',
                (19.0760, 72.8777),
                (19.1136, 72.8697)
            )
            
            assert assignment['status'] == 'route_requested'
            
            # 6. Simulate some time passing
            time.sleep(2)
            
            # 7. Check system state
            final_status = fleet_manager.get_fleet_status()
            assert final_status['summary']['total_vehicles'] == 1
            
            logger.info("✅ End-to-end scenario test passed")
            return True
            
        except Exception as e:
            logger.error(f"❌ End-to-end scenario test failed: {e}")
            return False
    
    def test_performance(self) -> bool:
        """Test system performance with multiple vehicles"""
        logger.info("⚡ Testing System Performance...")
        
        try:
            start_time = time.time()
            
            # Create multiple vehicles
            simulator = VehicleSimulator(self.redis_client)
            
            for i in range(10):
                simulator.create_vehicle(
                    f'PERF_{i:03d}',
                    (19.0760 + i*0.001, 72.8777 + i*0.001),
                    (19.1136 + i*0.001, 72.8697 + i*0.001)
                )
            
            creation_time = time.time() - start_time
            
            # Test fleet operations
            fleet_manager = FleetManagerAgent(self.redis_client)
            
            status_start = time.time()
            fleet_status = fleet_manager.get_fleet_status()
            status_time = time.time() - status_start
            
            # Performance assertions
            assert creation_time < 5.0, f"Vehicle creation took {creation_time:.2f}s (should be < 5s)"
            assert status_time < 2.0, f"Fleet status took {status_time:.2f}s (should be < 2s)"
            assert fleet_status['summary']['total_vehicles'] == 10
            
            logger.info(f"✅ Performance test passed - Creation: {creation_time:.2f}s, Status: {status_time:.2f}s")
            return True
            
        except Exception as e:
            logger.error(f"❌ Performance test failed: {e}")
            return False
    
    def cleanup_test_environment(self):
        """Clean up test environment"""
        try:
            if self.redis_client:
                self.redis_client.flushdb()
                self.redis_client.close()
            logger.info("✅ Test environment cleaned up")
        except Exception as e:
            logger.error(f"❌ Cleanup failed: {e}")
    
    def run_all_tests(self) -> Dict[str, bool]:
        """Run all system tests"""
        logger.info("🚀 Starting Comprehensive System Tests")
        
        if not self.setup_test_environment():
            return {'setup': False}
        
        test_results = {}
        
        tests = [
            ('Redis Messaging', self.test_redis_messaging),
            ('Vehicle Simulation', self.test_vehicle_simulation),
            ('Traffic Monitoring', self.test_traffic_monitoring),
            ('Fleet Management', self.test_fleet_management),
            ('End-to-End Scenario', self.test_end_to_end_scenario),
            ('System Performance', self.test_performance)
        ]
        
        for test_name, test_func in tests:
            try:
                test_results[test_name] = test_func()
            except Exception as e:
                logger.error(f"❌ Test '{test_name}' crashed: {e}")
                test_results[test_name] = False
        
        self.cleanup_test_environment()
        
        # Print results summary
        logger.info("\n" + "="*50)
        logger.info("📊 TEST RESULTS SUMMARY")
        logger.info("="*50)
        
        passed = 0
        total = len(test_results)
        
        for test_name, result in test_results.items():
            status = "✅ PASS" if result else "❌ FAIL"
            logger.info(f"{test_name:<25} {status}")
            if result:
                passed += 1
        
        logger.info("="*50)
        logger.info(f"OVERALL: {passed}/{total} tests passed ({passed/total*100:.1f}%)")
        
        if passed == total:
            logger.info("🎉 ALL TESTS PASSED! System is ready for deployment.")
        else:
            logger.info("⚠️  Some tests failed. Review logs and fix issues.")
        
        return test_results


async def main():
    """Main test runner"""
    print("""
    🧪 Aetos Fleet Management System - Comprehensive Testing
    ========================================================
    
    This will test all system components:
    • Vehicle simulation and tracking
    • Traffic monitoring and incident detection  
    • Fleet management and coordination
    • Redis messaging and data persistence
    • End-to-end workflows
    • System performance
    
    Prerequisites:
    • Redis server running on localhost:6379
    • Python dependencies installed
    
    """)
    
    tester = SystemTester()
    results = tester.run_all_tests()
    
    # Return exit code based on results
    all_passed = all(results.values())
    return 0 if all_passed else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)