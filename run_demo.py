#!/usr/bin/env python3
"""
Demo script for Aetos Fleet Management System
Runs without Mappls API for demonstration purposes
"""

import asyncio
import logging
import json
import time
import redis
from datetime import datetime
from typing import Dict, List, Tuple
import random

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


class DemoVehicleSimulator:
    """Demo vehicle simulator that works without external APIs"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis_client = redis_client
        self.vehicles = {}
        self.running = False
    
    def create_demo_vehicles(self):
        """Create demo vehicles in Mumbai area"""
        demo_vehicles = [
            {
                'id': 'DEMO_001',
                'position': [19.0760, 72.8777],  # Mumbai Central
                'destination': [19.1136, 72.8697],  # Andheri
                'status': 'en_route'
            },
            {
                'id': 'DEMO_002', 
                'position': [19.0544, 72.8406],  # Bandra
                'destination': [19.0176, 72.8162],  # Worli
                'status': 'idle'
            },
            {
                'id': 'DEMO_003',
                'position': [19.2183, 72.9781],  # Thane
                'destination': [19.0760, 72.8777],  # Mumbai Central
                'status': 'en_route'
            },
            {
                'id': 'DEMO_004',
                'position': [19.0176, 72.8162],  # Worli
                'destination': [19.2183, 72.9781],  # Thane
                'status': 'delayed'
            }
        ]
        
        for vehicle in demo_vehicles:
            vehicle_data = {
                'id': vehicle['id'],
                'current_position': vehicle['position'],
                'destination': vehicle['destination'],
                'status': vehicle['status'],
                'speed_kmh': random.uniform(25, 45),
                'distance_traveled_km': random.uniform(0, 15),
                'traffic_delay_minutes': random.uniform(0, 30) if vehicle['status'] == 'delayed' else 0,
                'last_update': datetime.now().isoformat(),
                'route': self._generate_demo_route(vehicle['position'], vehicle['destination']),
                'current_route_index': random.randint(0, 3),
                'estimated_arrival': (datetime.now()).isoformat(),
                'created_at': datetime.now().isoformat()
            }
            
            self.vehicles[vehicle['id']] = vehicle_data
            
            # Store in Redis
            vehicle_key = f"vehicle:{vehicle['id']}"
            self.redis_client.set(vehicle_key, json.dumps(vehicle_data))
            
            logger.info(f"Created demo vehicle {vehicle['id']} at {vehicle['position']}")
    
    def _generate_demo_route(self, origin: List[float], destination: List[float]) -> List[List[float]]:
        """Generate a simple demo route between two points"""
        route = [origin]
        
        # Add some intermediate points
        lat_diff = destination[0] - origin[0]
        lon_diff = destination[1] - origin[1]
        
        for i in range(1, 4):
            factor = i / 4
            intermediate = [
                origin[0] + lat_diff * factor + random.uniform(-0.01, 0.01),
                origin[1] + lon_diff * factor + random.uniform(-0.01, 0.01)
            ]
            route.append(intermediate)
        
        route.append(destination)
        return route
    
    def start_demo_simulation(self):
        """Start demo simulation with periodic updates"""
        self.running = True
        
        async def update_loop():
            while self.running:
                for vehicle_id, vehicle in self.vehicles.items():
                    # Simulate position updates
                    if vehicle['status'] == 'en_route':
                        self._update_demo_vehicle(vehicle_id, vehicle)
                
                await asyncio.sleep(10)  # Update every 10 seconds for demo
        
        asyncio.create_task(update_loop())
        logger.info("Demo simulation started")
    
    def _update_demo_vehicle(self, vehicle_id: str, vehicle: Dict):
        """Update demo vehicle position"""
        try:
            # Simulate movement along route
            route = vehicle.get('route', [])
            if not route:
                return
            
            current_index = vehicle.get('current_route_index', 0)
            
            # Move to next waypoint occasionally
            if random.random() < 0.3 and current_index < len(route) - 1:
                vehicle['current_route_index'] = current_index + 1
                vehicle['current_position'] = route[current_index + 1]
                
                # Check if reached destination
                if current_index + 1 >= len(route) - 1:
                    vehicle['status'] = 'arrived'
            
            # Update other fields
            vehicle['speed_kmh'] = max(5, vehicle['speed_kmh'] + random.uniform(-5, 5))
            vehicle['distance_traveled_km'] += random.uniform(0.1, 0.5)
            vehicle['last_update'] = datetime.now().isoformat()
            
            # Occasionally change status
            if random.random() < 0.1:
                statuses = ['en_route', 'delayed'] if vehicle['status'] != 'arrived' else ['arrived']
                vehicle['status'] = random.choice(statuses)
            
            # Update Redis
            vehicle_key = f"vehicle:{vehicle_id}"
            self.redis_client.set(vehicle_key, json.dumps(vehicle))
            
        except Exception as e:
            logger.error(f"Error updating demo vehicle {vehicle_id}: {e}")


class DemoTrafficGenerator:
    """Generate demo traffic incidents"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis_client = redis_client
        self.running = False
    
    def create_demo_incidents(self):
        """Create some demo traffic incidents"""
        demo_incidents = [
            {
                'incident_id': 'DEMO_INC_001',
                'type': 'accident',
                'location': [19.0856, 72.8745],
                'description': 'Minor accident on Western Express Highway',
                'severity': 'medium',
                'estimated_delay_minutes': 15,
                'detected_at': datetime.now().isoformat(),
                'source': 'demo'
            },
            {
                'incident_id': 'DEMO_INC_002',
                'type': 'roadwork',
                'location': [19.1200, 72.8600],
                'description': 'Road maintenance near Andheri station',
                'severity': 'low',
                'estimated_delay_minutes': 8,
                'detected_at': datetime.now().isoformat(),
                'source': 'demo'
            }
        ]
        
        for incident in demo_incidents:
            incident_key = f"simulated_incident:{incident['incident_id']}"
            self.redis_client.setex(incident_key, 1800, json.dumps(incident))  # 30 min TTL
            logger.info(f"Created demo incident {incident['incident_id']}")
    
    def start_incident_simulation(self):
        """Periodically create random incidents"""
        self.running = True
        
        async def incident_loop():
            while self.running:
                await asyncio.sleep(60)  # Every minute
                
                if random.random() < 0.2:  # 20% chance
                    self._create_random_incident()
        
        asyncio.create_task(incident_loop())
        logger.info("Demo incident simulation started")
    
    def _create_random_incident(self):
        """Create a random demo incident"""
        try:
            mumbai_locations = [
                ([19.0760, 72.8777], "Mumbai Central"),
                ([19.1136, 72.8697], "Andheri"),
                ([19.0544, 72.8406], "Bandra"),
                ([19.0176, 72.8162], "Worli"),
                ([19.2183, 72.9781], "Thane")
            ]
            
            location, area = random.choice(mumbai_locations)
            incident_types = ['congestion', 'breakdown', 'roadwork']
            
            incident = {
                'incident_id': f"DEMO_RND_{int(time.time())}",
                'type': random.choice(incident_types),
                'location': [
                    location[0] + random.uniform(-0.01, 0.01),
                    location[1] + random.uniform(-0.01, 0.01)
                ],
                'description': f'Random {random.choice(incident_types)} near {area}',
                'severity': random.choice(['low', 'medium']),
                'estimated_delay_minutes': random.randint(5, 25),
                'detected_at': datetime.now().isoformat(),
                'source': 'demo_random'
            }
            
            incident_key = f"simulated_incident:{incident['incident_id']}"
            self.redis_client.setex(incident_key, 900, json.dumps(incident))  # 15 min TTL
            
            logger.info(f"Created random incident {incident['incident_id']} near {area}")
            
        except Exception as e:
            logger.error(f"Error creating random incident: {e}")


async def run_demo():
    """Run the Aetos demo"""
    logger.info("🚀 Starting Aetos Demo Mode")
    
    try:
        # Connect to Redis
        redis_client = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)
        redis_client.ping()
        logger.info("✅ Connected to Redis")
        
        # Clear any existing data
        redis_client.flushdb()
        logger.info("🧹 Cleared existing Redis data")
        
        # Create demo components
        vehicle_sim = DemoVehicleSimulator(redis_client)
        traffic_gen = DemoTrafficGenerator(redis_client)
        
        # Initialize demo data
        vehicle_sim.create_demo_vehicles()
        traffic_gen.create_demo_incidents()
        
        # Start simulations
        vehicle_sim.start_demo_simulation()
        traffic_gen.start_incident_simulation()
        
        logger.info("✅ Demo simulation started successfully!")
        logger.info("📊 Open the dashboard at: http://localhost:8501")
        logger.info("🔄 Vehicles and incidents will update automatically")
        logger.info("⏹️  Press Ctrl+C to stop the demo")
        
        # Keep running
        while True:
            await asyncio.sleep(30)
            
            # Print status
            vehicle_count = len(redis_client.keys("vehicle:*"))
            incident_count = len(redis_client.keys("*incident*"))
            logger.info(f"📈 Status: {vehicle_count} vehicles, {incident_count} incidents")
            
    except redis.ConnectionError:
        logger.error("❌ Failed to connect to Redis. Please ensure Redis is running on localhost:6379")
        logger.info("💡 Start Redis with: redis-server")
    except KeyboardInterrupt:
        logger.info("🛑 Demo stopped by user")
    except Exception as e:
        logger.error(f"❌ Demo error: {e}")


if __name__ == "__main__":
    print("""
    🚚 Aetos Fleet Management System - DEMO MODE
    ==========================================
    
    This demo runs without HERE Maps API and simulates:
    • Vehicle movement and status updates
    • Traffic incidents and rerouting
    • Real-time dashboard data
    
    Prerequisites:
    1. Redis server running on localhost:6379
    2. Install requirements: pip install -r requirements.txt
    3. Start dashboard: streamlit run dashboard/app.py
    
    """)
    
    asyncio.run(run_demo())