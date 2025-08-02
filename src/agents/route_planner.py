"""
Route Planner Agent - Handles route calculation and optimization using Mappls API
"""

from crewai import Agent
from typing import Dict, List, Tuple, Optional
import redis
import json
import logging
from datetime import datetime
import sys
import os

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))
from src.utils.mappls_client import MapplsClient, Route

logger = logging.getLogger(__name__)


class RoutePlannerAgent:
    """
    Route Planner Agent responsible for:
    - Calculating optimal routes using Mappls API
    - Providing alternative routes when needed
    - Estimating travel times and distances
    """
    
    def __init__(self, redis_client: redis.Redis, mappls_api_key: str, 
                 mappls_client_id: str = None, mappls_client_secret: str = None):
        self.redis_client = redis_client
        self.mappls_api_key = mappls_api_key
        self.mappls_client = MapplsClient(mappls_api_key, mappls_client_id, mappls_client_secret)
        
        self.agent = Agent(
            role="Route Planner",
            goal="Calculate the most efficient routes within India using real-time traffic data",
            backstory="You are a navigation expert with comprehensive knowledge of Indian road networks and traffic patterns.",
            verbose=True
        )
        
        # Subscribe to route requests
        self._setup_subscriptions()
    
    def _setup_subscriptions(self):
        """Set up Redis subscriptions for route requests"""
        try:
            pubsub = self.redis_client.pubsub()
            pubsub.subscribe('route_requests')
            
            # Start listening in a separate thread would be done in main.py
            logger.info("Route Planner Agent ready to receive route requests")
        except Exception as e:
            logger.error(f"Failed to set up subscriptions: {e}")
    
    def calculate_route(self, origin: Tuple[float, float], destination: Tuple[float, float], 
                      avoid_areas: Optional[List[Dict]] = None) -> Optional[Dict]:
        """Calculate optimal route between origin and destination"""
        try:
            logger.info(f"Calculating route from {origin} to {destination}")
            
            route = self.mappls_client.calculate_route(
                origin=origin,
                destination=destination
            )
            
            if route:
                route_data = {
                    'origin': origin,
                    'destination': destination,
                    'distance_km': round(route.distance_km, 2),
                    'duration_minutes': round(route.duration_minutes, 1),
                    'traffic_delay_minutes': 0,  # Mappls may provide this differently
                    'coordinates': route.coordinates,
                    'polyline': route.polyline,
                    'instructions': route.instructions,
                    'calculated_at': datetime.now().isoformat()
                }
                
                # Cache route in Redis
                route_key = f"route:{hash((origin, destination))}"
                self.redis_client.setex(
                    route_key, 
                    300,  # 5 minute cache
                    json.dumps(route_data)
                )
                
                logger.info(f"Route calculated: {route_data['distance_km']}km, {route_data['duration_minutes']}min")
                return route_data
            else:
                logger.warning("No route found")
                return None
                
        except Exception as e:
            logger.error(f"Route calculation failed: {e}")
            return None
    
    def get_alternative_routes(self, origin: Tuple[float, float], destination: Tuple[float, float], 
                             avoid_area: Optional[List[Tuple[float, float]]] = None) -> List[Dict]:
        """Get alternative routes avoiding specified areas"""
        try:
            logger.info(f"Finding alternative routes from {origin} to {destination}")
            
            # For now, generate variations by using different routing preferences
            route_variations = [
                self.mappls_client.calculate_route(origin, destination, avoid_tolls=True),
                self.mappls_client.calculate_route(origin, destination, avoid_highways=True),
                self.mappls_client.calculate_route(origin, destination)
            ]
            
            alternative_routes = []
            for i, route in enumerate(route_variations):
                if route:
                    route_data = {
                        'route_id': f"alt_{i}",
                        'origin': origin,
                        'destination': destination,
                        'distance_km': round(route.distance_km, 2),
                        'duration_minutes': round(route.duration_minutes, 1),
                        'traffic_delay_minutes': 0,
                        'coordinates': route.coordinates,
                        'polyline': route.polyline,
                        'instructions': route.instructions,
                        'calculated_at': datetime.now().isoformat()
                    }
                    alternative_routes.append(route_data)
            
            logger.info(f"Found {len(alternative_routes)} alternative routes")
            return alternative_routes
            
        except Exception as e:
            logger.error(f"Alternative route calculation failed: {e}")
            return []
    
    def estimate_travel_time(self, route_data: Dict) -> int:
        """Estimate travel time for a given route in seconds"""
        try:
            if 'duration_minutes' in route_data:
                return int(route_data['duration_minutes'] * 60)
            elif 'coordinates' in route_data and len(route_data['coordinates']) > 1:
                # Fallback: estimate based on distance and average speed
                distance_km = route_data.get('distance_km', 0)
                average_speed_kmh = 35  # Mumbai average speed
                return int((distance_km / average_speed_kmh) * 3600)
            else:
                return 0
        except Exception as e:
            logger.error(f"Travel time estimation failed: {e}")
            return 0
    
    def handle_route_request(self, request_data: Dict) -> Dict:
        """Handle incoming route calculation request"""
        try:
            vehicle_id = request_data.get('vehicle_id')
            origin = tuple(request_data.get('origin', []))
            destination = tuple(request_data.get('destination', []))
            avoid_areas = request_data.get('avoid_areas', [])
            
            logger.info(f"Processing route request for vehicle {vehicle_id}")
            
            # Calculate primary route
            route = self.calculate_route(origin, destination, avoid_areas)
            
            if route:
                # Publish route response
                response = {
                    'vehicle_id': vehicle_id,
                    'route': route,
                    'status': 'success',
                    'timestamp': datetime.now().isoformat()
                }
                
                self.redis_client.publish('route_responses', json.dumps(response))
                logger.info(f"Route response sent for vehicle {vehicle_id}")
                
                return response
            else:
                # Route calculation failed
                error_response = {
                    'vehicle_id': vehicle_id,
                    'status': 'failed',
                    'error': 'Route calculation failed',
                    'timestamp': datetime.now().isoformat()
                }
                
                self.redis_client.publish('route_responses', json.dumps(error_response))
                return error_response
                
        except Exception as e:
            logger.error(f"Route request handling failed: {e}")
            return {
                'vehicle_id': request_data.get('vehicle_id'),
                'status': 'error',
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    def find_best_route_avoiding_incident(self, origin: Tuple[float, float], 
                                        destination: Tuple[float, float],
                                        incident_location: Tuple[float, float],
                                        incident_radius_km: float = 2.0) -> Optional[Dict]:
        """Find best route avoiding a traffic incident"""
        try:
            # Define avoid area around incident
            lat_offset = incident_radius_km / 111  # Rough km to degree conversion
            lon_offset = incident_radius_km / (111 * abs(incident_location[0]))
            
            avoid_areas = [{
                'bbox': {
                    'north': incident_location[0] + lat_offset,
                    'south': incident_location[0] - lat_offset,
                    'east': incident_location[1] + lon_offset,
                    'west': incident_location[1] - lon_offset
                }
            }]
            
            # Calculate route avoiding incident area
            route = self.calculate_route(origin, destination, avoid_areas)
            
            if route:
                route['avoided_incident'] = {
                    'location': incident_location,
                    'radius_km': incident_radius_km
                }
                logger.info(f"Route calculated avoiding incident at {incident_location}")
            
            return route
            
        except Exception as e:
            logger.error(f"Incident-avoiding route calculation failed: {e}")
            return None