"""
Main entry point for Aetos agents and services
"""

import argparse
import asyncio
import logging
import sys
import os
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

from config.config import settings
from src.services.redis_broker import RedisBroker
from src.services.vehicle_simulator import VehicleSimulator
from src.agents.fleet_manager import FleetManagerAgent
from src.agents.route_planner import RoutePlannerAgent
from src.agents.traffic_scout import TrafficScoutAgent


# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'logs/{os.path.basename(__file__)}.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class AetosOrchestrator:
    """
    Main orchestrator for Aetos system components
    """
    
    def __init__(self):
        self.redis_broker = RedisBroker(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db
        )
        self.running = False
    
    async def start_fleet_manager(self):
        """Start Fleet Manager Agent"""
        logger.info("Starting Fleet Manager Agent...")
        
        redis_client = self.redis_broker.get_client()
        if not redis_client:
            logger.error("Failed to connect to Redis. Exiting.")
            return
        
        fleet_manager = FleetManagerAgent(redis_client)
        
        # Subscribe to relevant channels with proper handlers
        self.redis_broker.subscribe_to_channel(
            'reroute_requests',
            lambda msg: self._handle_reroute_request(fleet_manager, msg)
        )
        
        self.redis_broker.subscribe_to_channel(
            'incident_alerts',
            lambda msg: self._handle_incident_alert(fleet_manager, msg)
        )
        
        logger.info("Fleet Manager Agent started successfully")
        
        # Keep the agent running and periodically optimize fleet
        self.running = True
        last_optimization = 0
        
        while self.running:
            try:
                # Run fleet optimization every 5 minutes
                current_time = asyncio.get_event_loop().time()
                if current_time - last_optimization > 300:  # 5 minutes
                    optimization_result = fleet_manager.optimize_fleet_assignments()
                    logger.info(f"Fleet optimization: {optimization_result}")
                    last_optimization = current_time
                
                await asyncio.sleep(10)  # Check every 10 seconds
                
            except Exception as e:
                logger.error(f"Error in fleet manager loop: {e}")
                await asyncio.sleep(5)
    
    async def start_route_planner(self):
        """Start Route Planner Agent"""
        logger.info("Starting Route Planner Agent...")
        
        redis_client = self.redis_broker.get_client()
        if not redis_client:
            logger.error("Failed to connect to Redis. Exiting.")
            return
        
        route_planner = RoutePlannerAgent(
            redis_client, 
            settings.mappls_api_key,
            settings.mappls_client_id,
            settings.mappls_client_secret
        )
        
        # Subscribe to route calculation requests
        self.redis_broker.subscribe_to_channel(
            'route_requests',
            lambda msg: self._handle_route_request(route_planner, msg)
        )
        
        logger.info("Route Planner Agent started successfully")
        
        self.running = True
        while self.running:
            try:
                await asyncio.sleep(1)
            except Exception as e:
                logger.error(f"Error in route planner loop: {e}")
                await asyncio.sleep(5)
    
    async def start_traffic_scout(self):
        """Start Traffic Scout Agent"""
        logger.info("Starting Traffic Scout Agent...")
        
        redis_client = self.redis_broker.get_client()
        if not redis_client:
            logger.error("Failed to connect to Redis. Exiting.")
            return
        
        traffic_scout = TrafficScoutAgent(
            redis_client,
            settings.mappls_api_key,
            settings.mappls_client_id,
            settings.mappls_client_secret
        )
        
        # Start traffic monitoring
        traffic_scout.start_monitoring(interval_seconds=60)
        
        logger.info("Traffic Scout Agent started successfully")
        
        self.running = True
        while self.running:
            try:
                await asyncio.sleep(10)  # Check every 10 seconds
            except Exception as e:
                logger.error(f"Error in traffic scout loop: {e}")
                await asyncio.sleep(5)
    
    async def start_vehicle_simulator(self):
        """Start Vehicle Simulator Service"""
        logger.info("Starting Vehicle Simulator...")
        
        redis_client = self.redis_broker.get_client()
        if not redis_client:
            logger.error("Failed to connect to Redis. Exiting.")
            return
        
        simulator = VehicleSimulator(redis_client)
        
        # Create some test vehicles with Mumbai locations
        test_vehicles = [
            {
                'id': 'V001',
                'position': (19.0760, 72.8777),  # Mumbai Central
                'destination': (19.1136, 72.8697)  # Andheri
            },
            {
                'id': 'V002',
                'position': (19.0544, 72.8406),  # Bandra
                'destination': (19.0176, 72.8162)  # Worli
            },
            {
                'id': 'V003',
                'position': (19.2183, 72.9781),  # Thane
                'destination': (19.0760, 72.8777)  # Mumbai Central
            },
            {
                'id': 'V004',
                'position': (19.0176, 72.8162),  # Worli
                'destination': (19.2183, 72.9781)  # Thane
            }
        ]
        
        # Create vehicles
        for vehicle in test_vehicles:
            simulator.create_vehicle(
                vehicle['id'],
                vehicle['position'],
                vehicle['destination']
            )
        
        # Start simulation
        simulator.start_simulation()
        logger.info(f"Vehicle Simulator started with {len(test_vehicles)} vehicles")
        
        # Assign routes to some vehicles for immediate testing
        await asyncio.sleep(2)  # Let vehicles initialize
        
        # Request routes for vehicles via Fleet Manager
        from datetime import datetime
        import json
        
        for vehicle in test_vehicles[:2]:  # Assign routes to first 2 vehicles
            route_request = {
                'vehicle_id': vehicle['id'],
                'origin': vehicle['position'],
                'destination': vehicle['destination'],
                'priority': 'normal',
                'requested_at': datetime.now().isoformat()
            }
            redis_client.publish('route_requests', json.dumps(route_request))
            logger.info(f"Route requested for vehicle {vehicle['id']}")
        
        self.running = True
        while self.running:
            try:
                # Periodically print simulation stats
                stats = simulator.get_simulation_stats()
                if stats.get('total_vehicles', 0) > 0:
                    logger.info(f"Simulation stats: {stats['active_vehicles']} active, "
                               f"{stats['idle_vehicles']} idle, "
                               f"{stats['arrived_vehicles']} arrived")
                
                await asyncio.sleep(30)  # Print stats every 30 seconds
                
            except Exception as e:
                logger.error(f"Error in vehicle simulator loop: {e}")
                await asyncio.sleep(5)
    
    def _handle_reroute_request(self, fleet_manager: FleetManagerAgent, message: Dict):
        """Handle reroute request messages"""
        try:
            data = message.get('data', {})
            logger.info(f"Handling reroute request: {data}")
            result = fleet_manager.handle_reroute_request(data)
            logger.info(f"Reroute request result: {result}")
        except Exception as e:
            logger.error(f"Error handling reroute request: {e}")
    
    def _handle_incident_alert(self, fleet_manager: FleetManagerAgent, message: Dict):
        """Handle incident alert messages"""
        try:
            data = message.get('data', {})
            logger.info(f"Handling incident alert: {data}")
            result = fleet_manager.handle_incident_alert(data)
            logger.info(f"Incident alert result: {result}")
        except Exception as e:
            logger.error(f"Error handling incident alert: {e}")
    
    def _handle_route_request(self, route_planner: RoutePlannerAgent, message: Dict):
        """Handle route calculation requests"""
        try:
            data = message.get('data', {})
            logger.info(f"Handling route request: {data}")
            result = route_planner.handle_route_request(data)
            logger.info(f"Route request result: {result}")
        except Exception as e:
            logger.error(f"Error handling route request: {e}")
    
    def stop(self):
        """Stop the orchestrator"""
        logger.info("Stopping Aetos Orchestrator...")
        self.running = False


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Aetos Multi-Agent Logistics System')
    parser.add_argument(
        '--agent',
        choices=['fleet_manager', 'route_planner', 'traffic_scout'],
        help='Start specific agent'
    )
    parser.add_argument(
        '--service',
        choices=['vehicle_simulator'],
        help='Start specific service'
    )
    
    args = parser.parse_args()
    
    orchestrator = AetosOrchestrator()
    
    try:
        if args.agent == 'fleet_manager':
            await orchestrator.start_fleet_manager()
        elif args.agent == 'route_planner':
            await orchestrator.start_route_planner()
        elif args.agent == 'traffic_scout':
            await orchestrator.start_traffic_scout()
        elif args.service == 'vehicle_simulator':
            await orchestrator.start_vehicle_simulator()
        else:
            print("Please specify --agent or --service to start")
            parser.print_help()
            
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
    finally:
        orchestrator.stop()


if __name__ == "__main__":
    asyncio.run(main())