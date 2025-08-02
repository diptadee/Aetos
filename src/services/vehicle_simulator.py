"""
Vehicle Simulator - Simulates realistic vehicle movement patterns
"""

import time
import redis
import json
import threading
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
import random
import math
import logging

logger = logging.getLogger(__name__)


class VehicleSimulator:
    """
    Simulates vehicle movement with realistic patterns:
    - Updates vehicle positions every 30 seconds
    - Follows assigned routes
    - Responds to rerouting commands
    - Simulates realistic Mumbai traffic conditions
    """
    
    def __init__(self, redis_client: redis.Redis):
        self.redis_client = redis_client
        self.vehicles = {}
        self.simulation_active = False
        self.update_interval = 30  # seconds
        
        # Traffic simulation parameters
        self.base_speed_kmh = 35  # Average Mumbai city speed
        self.traffic_variance = 0.3  # Speed can vary by ±30%
        self.congestion_probability = 0.15  # 15% chance of hitting congestion
        
        # Set up subscriptions for route assignments
        self._setup_subscriptions()
    
    def _setup_subscriptions(self):
        """Set up Redis subscriptions for route responses"""
        try:
            pubsub = self.redis_client.pubsub()
            pubsub.subscribe('route_responses')
            
            # Start listening thread
            self.listener_thread = threading.Thread(
                target=self._listen_for_route_responses, 
                daemon=True
            )
            self.listener_thread.start()
            
            logger.info("Vehicle Simulator subscriptions set up")
        except Exception as e:
            logger.error(f"Failed to set up subscriptions: {e}")
    
    def _listen_for_route_responses(self):
        """Listen for route calculation responses"""
        try:
            pubsub = self.redis_client.pubsub()
            pubsub.subscribe('route_responses')
            
            for message in pubsub.listen():
                if message['type'] == 'message':
                    try:
                        route_response = json.loads(message['data'])
                        self._handle_route_response(route_response)
                    except Exception as e:
                        logger.error(f"Error processing route response: {e}")
                        
        except Exception as e:
            logger.error(f"Route response listener error: {e}")
    
    def _handle_route_response(self, response: Dict):
        """Handle route calculation response"""
        try:
            vehicle_id = response.get('vehicle_id')
            status = response.get('status')
            
            if vehicle_id not in self.vehicles:
                logger.warning(f"Received route for unknown vehicle: {vehicle_id}")
                return
            
            if status == 'success':
                route_data = response.get('route', {})
                coordinates = route_data.get('coordinates', [])
                
                if coordinates:
                    self.assign_route(vehicle_id, coordinates)
                    logger.info(f"Route assigned to vehicle {vehicle_id}: {len(coordinates)} waypoints")
                else:
                    # Use fallback route if no coordinates
                    self._assign_fallback_route(vehicle_id)
            else:
                logger.warning(f"Route calculation failed for vehicle {vehicle_id}: {response.get('error')}")
                self._assign_fallback_route(vehicle_id)
                
        except Exception as e:
            logger.error(f"Error handling route response: {e}")
    
    def _assign_fallback_route(self, vehicle_id: str):
        """Assign a fallback route when route calculation fails"""
        try:
            vehicle = self.vehicles[vehicle_id]
            origin = vehicle['current_position']
            destination = vehicle['destination']
            
            # Create simple direct route with some intermediate points
            lat_diff = destination[0] - origin[0]
            lon_diff = destination[1] - origin[1]
            
            # Add 3 intermediate points
            fallback_route = [
                origin,
                (origin[0] + lat_diff * 0.33, origin[1] + lon_diff * 0.33),
                (origin[0] + lat_diff * 0.66, origin[1] + lon_diff * 0.66),
                destination
            ]
            
            self.assign_route(vehicle_id, fallback_route)
            logger.info(f"Fallback route assigned to vehicle {vehicle_id}")
            
        except Exception as e:
            logger.error(f"Error assigning fallback route: {e}")
    
    def create_vehicle(self, vehicle_id: str, initial_position: Tuple[float, float], 
                      destination: Tuple[float, float]) -> Dict:
        """Create a new simulated vehicle"""
        try:
            vehicle_data = {
                'id': vehicle_id,
                'current_position': initial_position,
                'destination': destination,
                'status': 'idle',
                'route': [],
                'current_route_index': 0,
                'last_update': datetime.now().isoformat(),
                'speed_kmh': self.base_speed_kmh + random.uniform(-5, 10),  # Vary initial speed
                'estimated_arrival': None,
                'distance_traveled_km': 0.0,
                'traffic_delay_minutes': 0,
                'total_stops': 0,
                'created_at': datetime.now().isoformat()
            }
            
            self.vehicles[vehicle_id] = vehicle_data
            
            # Store in Redis for other agents
            vehicle_key = f"vehicle:{vehicle_id}"
            self.redis_client.set(vehicle_key, json.dumps(vehicle_data))
            
            self._publish_vehicle_update(vehicle_id, vehicle_data)
            
            logger.info(f"Created vehicle {vehicle_id} at {initial_position}")
            return vehicle_data
            
        except Exception as e:
            logger.error(f"Error creating vehicle {vehicle_id}: {e}")
            return {}
    
    def start_simulation(self):
        """Start the vehicle simulation loop"""
        if self.simulation_active:
            logger.warning("Simulation already running")
            return
            
        self.simulation_active = True
        self.simulation_thread = threading.Thread(target=self._simulation_loop, daemon=True)
        self.simulation_thread.start()
        
        logger.info("Vehicle simulation started")
    
    def stop_simulation(self):
        """Stop the vehicle simulation"""
        self.simulation_active = False
        logger.info("Vehicle simulation stopped")
    
    def assign_route(self, vehicle_id: str, route_coordinates: List[Tuple[float, float]]):
        """Assign a new route to a vehicle"""
        try:
            if vehicle_id not in self.vehicles:
                logger.warning(f"Cannot assign route to unknown vehicle: {vehicle_id}")
                return
            
            # Update vehicle with new route
            self.vehicles[vehicle_id]['route'] = route_coordinates
            self.vehicles[vehicle_id]['current_route_index'] = 0
            self.vehicles[vehicle_id]['status'] = 'en_route'
            self.vehicles[vehicle_id]['route_assigned_at'] = datetime.now().isoformat()
            
            # Calculate estimated arrival time
            total_distance = self._calculate_route_distance(route_coordinates)
            estimated_time_hours = total_distance / self.vehicles[vehicle_id]['speed_kmh']
            estimated_arrival = datetime.now() + timedelta(hours=estimated_time_hours)
            self.vehicles[vehicle_id]['estimated_arrival'] = estimated_arrival.isoformat()
            
            # Update Redis
            vehicle_key = f"vehicle:{vehicle_id}"
            self.redis_client.set(vehicle_key, json.dumps(self.vehicles[vehicle_id]))
            
            logger.info(f"Route assigned to vehicle {vehicle_id}: {len(route_coordinates)} points, "
                       f"estimated {total_distance:.1f}km")
                       
        except Exception as e:
            logger.error(f"Error assigning route to vehicle {vehicle_id}: {e}")
    
    def _simulation_loop(self):
        """Main simulation loop - updates vehicle positions"""
        logger.info("Starting vehicle simulation loop")
        
        while self.simulation_active:
            try:
                updated_vehicles = []
                
                for vehicle_id, vehicle in self.vehicles.items():
                    if vehicle['status'] == 'en_route' and vehicle['route']:
                        self._update_vehicle_position(vehicle_id, vehicle)
                        updated_vehicles.append(vehicle_id)
                
                if updated_vehicles:
                    logger.debug(f"Updated {len(updated_vehicles)} vehicles")
                
                time.sleep(self.update_interval)
                
            except Exception as e:
                logger.error(f"Error in simulation loop: {e}")
                time.sleep(5)  # Short pause before retrying
    
    def _update_vehicle_position(self, vehicle_id: str, vehicle: Dict):
        """Update a single vehicle's position along its route"""
        try:
            route = vehicle['route']
            current_index = vehicle['current_route_index']
            
            if current_index >= len(route) - 1:
                # Vehicle has reached destination
                self._handle_vehicle_arrival(vehicle_id, vehicle)
                return
            
            current_pos = vehicle['current_position']
            next_waypoint = route[current_index + 1]
            
            # Calculate movement towards next waypoint
            distance_to_next = self._calculate_distance(current_pos, next_waypoint)
            
            # Simulate traffic conditions
            current_speed = self._simulate_traffic_speed(vehicle)
            
            # Calculate how far vehicle moves in this update interval
            distance_per_second = current_speed / 3600  # km/s
            movement_distance = distance_per_second * self.update_interval  # km
            
            if movement_distance >= distance_to_next:
                # Vehicle reaches next waypoint
                vehicle['current_position'] = next_waypoint
                vehicle['current_route_index'] = current_index + 1
                vehicle['total_stops'] += 1
                
                # Check if this was the final waypoint
                if current_index + 1 >= len(route) - 1:
                    self._handle_vehicle_arrival(vehicle_id, vehicle)
                    return
            else:
                # Vehicle moves partway to next waypoint
                new_position = self._interpolate_position(
                    current_pos, next_waypoint, movement_distance / distance_to_next
                )
                vehicle['current_position'] = new_position
            
            # Update vehicle data
            vehicle['last_update'] = datetime.now().isoformat()
            vehicle['speed_kmh'] = current_speed
            vehicle['distance_traveled_km'] += movement_distance
            
            # Update Redis
            vehicle_key = f"vehicle:{vehicle_id}"
            self.redis_client.set(vehicle_key, json.dumps(vehicle))
            
            # Publish update
            self._publish_vehicle_update(vehicle_id, vehicle)
            
        except Exception as e:
            logger.error(f"Error updating vehicle {vehicle_id} position: {e}")
    
    def _simulate_traffic_speed(self, vehicle: Dict) -> float:
        """Simulate realistic traffic speed variations"""
        base_speed = vehicle.get('speed_kmh', self.base_speed_kmh)
        
        # Random traffic conditions
        if random.random() < self.congestion_probability:
            # Hit congestion - significantly reduce speed
            congestion_factor = random.uniform(0.2, 0.6)  # 20-60% of normal speed
            current_speed = base_speed * congestion_factor
            
            # Add some delay
            delay_minutes = random.uniform(5, 20)
            vehicle['traffic_delay_minutes'] = vehicle.get('traffic_delay_minutes', 0) + delay_minutes
            
            # Update status if severe congestion
            if congestion_factor < 0.4:
                vehicle['status'] = 'delayed'
        else:
            # Normal traffic variation
            speed_factor = 1 + random.uniform(-self.traffic_variance, self.traffic_variance)
            current_speed = base_speed * speed_factor
            
            # Reset status if it was delayed
            if vehicle['status'] == 'delayed':
                vehicle['status'] = 'en_route'
        
        # Ensure speed doesn't go below 5 km/h or above 60 km/h
        return max(5, min(current_speed, 60))
    
    def _handle_vehicle_arrival(self, vehicle_id: str, vehicle: Dict):
        """Handle vehicle reaching its destination"""
        try:
            vehicle['status'] = 'arrived'
            vehicle['arrival_time'] = datetime.now().isoformat()
            
            # Calculate journey metrics
            if 'route_assigned_at' in vehicle:
                start_time = datetime.fromisoformat(vehicle['route_assigned_at'])
                end_time = datetime.now()
                journey_duration = (end_time - start_time).total_seconds() / 60  # minutes
                vehicle['actual_journey_time_minutes'] = journey_duration
            
            # Update Redis
            vehicle_key = f"vehicle:{vehicle_id}"
            self.redis_client.set(vehicle_key, json.dumps(vehicle))
            
            # Publish arrival event
            arrival_event = {
                'event_type': 'vehicle_arrival',
                'vehicle_id': vehicle_id,
                'destination': vehicle['destination'],
                'journey_time_minutes': vehicle.get('actual_journey_time_minutes', 0),
                'distance_traveled_km': vehicle.get('distance_traveled_km', 0),
                'traffic_delay_minutes': vehicle.get('traffic_delay_minutes', 0),
                'timestamp': datetime.now().isoformat()
            }
            
            self.redis_client.publish('vehicle_events', json.dumps(arrival_event))
            
            logger.info(f"Vehicle {vehicle_id} arrived at destination. "
                       f"Journey: {vehicle.get('distance_traveled_km', 0):.1f}km, "
                       f"{vehicle.get('actual_journey_time_minutes', 0):.1f}min")
                       
            # After a delay, make vehicle available for new assignments
            self._schedule_vehicle_reset(vehicle_id, delay_minutes=5)
            
        except Exception as e:
            logger.error(f"Error handling arrival for vehicle {vehicle_id}: {e}")
    
    def _schedule_vehicle_reset(self, vehicle_id: str, delay_minutes: int = 5):
        """Schedule vehicle to become idle after arrival"""
        def reset_vehicle():
            time.sleep(delay_minutes * 60)  # Convert to seconds
            if vehicle_id in self.vehicles:
                self.vehicles[vehicle_id]['status'] = 'idle'
                vehicle_key = f"vehicle:{vehicle_id}"
                self.redis_client.set(vehicle_key, json.dumps(self.vehicles[vehicle_id]))
                logger.info(f"Vehicle {vehicle_id} reset to idle status")
        
        reset_thread = threading.Thread(target=reset_vehicle, daemon=True)
        reset_thread.start()
    
    def _calculate_distance(self, pos1: Tuple[float, float], pos2: Tuple[float, float]) -> float:
        """Calculate distance between two positions in kilometers"""
        lat1, lon1 = pos1
        lat2, lon2 = pos2
        
        # Haversine formula for great circle distance
        R = 6371  # Earth radius in km
        
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        
        a = (math.sin(dlat/2) * math.sin(dlat/2) + 
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * 
             math.sin(dlon/2) * math.sin(dlon/2))
        
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        distance = R * c
        
        return distance
    
    def _calculate_route_distance(self, route: List[Tuple[float, float]]) -> float:
        """Calculate total distance of a route"""
        total_distance = 0
        for i in range(len(route) - 1):
            total_distance += self._calculate_distance(route[i], route[i + 1])
        return total_distance
    
    def _interpolate_position(self, pos1: Tuple[float, float], pos2: Tuple[float, float], ratio: float) -> Tuple[float, float]:
        """Interpolate position between two points"""
        lat1, lon1 = pos1
        lat2, lon2 = pos2
        
        new_lat = lat1 + (lat2 - lat1) * ratio
        new_lon = lon1 + (lon2 - lon1) * ratio
        
        return (new_lat, new_lon)
    
    def _publish_vehicle_update(self, vehicle_id: str, vehicle_data: Dict):
        """Publish vehicle update to Redis"""
        try:
            update_message = {
                'vehicle_id': vehicle_id,
                'data': vehicle_data,
                'timestamp': datetime.now().isoformat()
            }
            
            self.redis_client.publish('vehicle_updates', json.dumps(update_message))
            
        except Exception as e:
            logger.error(f"Error publishing vehicle update for {vehicle_id}: {e}")
    
    def get_simulation_stats(self) -> Dict:
        """Get current simulation statistics"""
        try:
            stats = {
                'total_vehicles': len(self.vehicles),
                'active_vehicles': sum(1 for v in self.vehicles.values() if v['status'] == 'en_route'),
                'idle_vehicles': sum(1 for v in self.vehicles.values() if v['status'] == 'idle'),
                'arrived_vehicles': sum(1 for v in self.vehicles.values() if v['status'] == 'arrived'),
                'delayed_vehicles': sum(1 for v in self.vehicles.values() if v['status'] == 'delayed'),
                'simulation_active': self.simulation_active,
                'update_interval_seconds': self.update_interval,
                'total_distance_traveled': sum(v.get('distance_traveled_km', 0) for v in self.vehicles.values()),
                'average_speed': sum(v.get('speed_kmh', 0) for v in self.vehicles.values()) / max(len(self.vehicles), 1),
                'stats_timestamp': datetime.now().isoformat()
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"Error calculating simulation stats: {e}")
            return {
                'error': str(e),
                'stats_timestamp': datetime.now().isoformat()
            }