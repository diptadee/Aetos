"""
Traffic Scout Agent - Monitors traffic conditions and detects incidents
"""

from crewai import Agent
from typing import Dict, List, Optional
import redis
import json
from datetime import datetime, timedelta
import logging
import threading
import time
import random
import sys
import os

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))
from src.utils.mappls_client import MapplsClient, TrafficIncident
from config.config import get_mmr_bounds

logger = logging.getLogger(__name__)


class TrafficScoutAgent:
    """
    Traffic Scout Agent responsible for:
    - Monitoring real-time traffic conditions
    - Detecting severe traffic incidents
    - Alerting other agents about traffic issues
    """
    
    def __init__(self, redis_client: redis.Redis, mappls_api_key: str, 
                 mappls_client_id: str = None, mappls_client_secret: str = None):
        self.redis_client = redis_client
        self.mappls_api_key = mappls_api_key
        self.mappls_client = MapplsClient(mappls_api_key, mappls_client_id, mappls_client_secret)
        self.monitoring = False
        self.known_incidents = {}  # Track incidents to avoid duplicate alerts
        
        self.agent = Agent(
            role="Traffic Scout",
            goal="Monitor traffic conditions and detect incidents that could impact delivery routes",
            backstory="You are a traffic monitoring specialist with expertise in analyzing real-time traffic data across Indian metropolitan areas.",
            verbose=True
        )
        
        # Mumbai Metropolitan Region bounds
        self.mmr_bounds = get_mmr_bounds()
    
    def start_monitoring(self, interval_seconds: int = 60):
        """Start continuous traffic monitoring"""
        self.monitoring = True
        logger.info("Starting traffic monitoring...")
        
        def monitor_loop():
            while self.monitoring:
                try:
                    self._monitor_cycle()
                    time.sleep(interval_seconds)
                except Exception as e:
                    logger.error(f"Error in monitoring cycle: {e}")
                    time.sleep(10)  # Short pause before retrying
        
        monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        monitor_thread.start()
        logger.info("Traffic monitoring started")
    
    def stop_monitoring(self):
        """Stop traffic monitoring"""
        self.monitoring = False
        logger.info("Traffic monitoring stopped")
    
    def _monitor_cycle(self):
        """Single monitoring cycle"""
        try:
            # Monitor MMR area for incidents
            incidents = self.detect_incidents(self.mmr_bounds)
            
            # Process each incident
            for incident in incidents:
                incident_id = incident.get('incident_id')
                
                # Check if this is a new or updated incident
                if self._is_new_or_updated_incident(incident):
                    self.known_incidents[incident_id] = incident
                    
                    # Assess severity
                    severity = self.assess_incident_severity(incident)
                    incident['severity_assessed'] = severity
                    
                    # Find affected vehicles
                    affected_vehicles = self._find_affected_vehicles(incident)
                    
                    # Publish alert if severe enough
                    if severity in ['high', 'severe']:
                        self.publish_incident_alert(incident, affected_vehicles)
                        logger.info(f"Published alert for {severity} incident: {incident_id}")
            
            # Clean up old incidents
            self._cleanup_old_incidents()
            
            # Simulate some incidents for demo purposes
            if random.random() < 0.1:  # 10% chance to simulate incident
                self._simulate_traffic_incident()
            
        except Exception as e:
            logger.error(f"Error in monitoring cycle: {e}")
    
    def monitor_route_traffic(self, route_coordinates: List[Dict]) -> Dict:
        """Monitor traffic conditions along a specific route"""
        try:
            if not route_coordinates:
                return {'status': 'no_route', 'incidents': []}
            
            # Create bounding box around route
            lats = [coord[0] for coord in route_coordinates if len(coord) >= 2]
            lons = [coord[1] for coord in route_coordinates if len(coord) >= 2]
            
            if not lats or not lons:
                return {'status': 'invalid_route', 'incidents': []}
            
            route_bbox = {
                'north': max(lats) + 0.01,  # Add small buffer
                'south': min(lats) - 0.01,
                'east': max(lons) + 0.01,
                'west': min(lons) - 0.01
            }
            
            # Get incidents in route area
            incidents = self.detect_incidents(route_bbox)
            
            # Calculate total delay estimate
            total_delay_minutes = sum(
                incident.get('estimated_delay_minutes', 0) 
                for incident in incidents
            )
            
            return {
                'status': 'monitored',
                'incidents': incidents,
                'total_incidents': len(incidents),
                'estimated_delay_minutes': total_delay_minutes,
                'monitored_at': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Route traffic monitoring failed: {e}")
            return {'status': 'error', 'error': str(e)}
    
    def detect_incidents(self, area_bounds: Dict) -> List[Dict]:
        """Detect traffic incidents within specified area bounds"""
        try:
            # Get incidents from Mappls API
            mappls_incidents = self.mappls_client.get_traffic_info(area_bounds)
            
            incidents = []
            for mappls_incident in mappls_incidents:
                incident_data = {
                    'incident_id': mappls_incident.incident_id,
                    'type': mappls_incident.type,
                    'location': mappls_incident.location,
                    'description': mappls_incident.description,
                    'severity': mappls_incident.severity,
                    'estimated_delay_minutes': mappls_incident.estimated_delay_minutes,
                    'detected_at': datetime.now().isoformat(),
                    'source': 'mappls'
                }
                incidents.append(incident_data)
            
            # Add any simulated incidents from Redis
            simulated_incidents = self._get_simulated_incidents(area_bounds)
            incidents.extend(simulated_incidents)
            
            logger.info(f"Detected {len(incidents)} incidents in area")
            return incidents
            
        except Exception as e:
            logger.error(f"Incident detection failed: {e}")
            return []
    
    def assess_incident_severity(self, incident_data: Dict) -> str:
        """Assess severity of traffic incident (low, medium, high, severe)"""
        try:
            incident_type = incident_data.get('type', '').lower()
            delay_minutes = incident_data.get('estimated_delay_minutes', 0)
            description = incident_data.get('description', '').lower()
            
            # Base severity on type
            type_severity = {
                'accident': 'high',
                'closure': 'severe',
                'roadwork': 'medium',
                'congestion': 'low',
                'breakdown': 'medium'
            }.get(incident_type, 'low')
            
            # Adjust based on delay time
            if delay_minutes >= 60:
                severity = 'severe'
            elif delay_minutes >= 30:
                severity = 'high'
            elif delay_minutes >= 15:
                severity = 'medium'
            else:
                severity = 'low'
            
            # Upgrade severity for critical keywords
            critical_keywords = ['multi-vehicle', 'major', 'highway', 'express', 'closure']
            if any(keyword in description for keyword in critical_keywords):
                severity_levels = ['low', 'medium', 'high', 'severe']
                current_index = severity_levels.index(severity)
                if current_index < len(severity_levels) - 1:
                    severity = severity_levels[current_index + 1]
            
            return severity
            
        except Exception as e:
            logger.error(f"Severity assessment failed: {e}")
            return 'medium'
    
    def publish_incident_alert(self, incident: Dict, affected_vehicles: List[str]) -> None:
        """Publish incident alert to Redis for other agents"""
        try:
            alert = {
                'alert_type': 'traffic_incident',
                'incident': incident,
                'affected_vehicles': affected_vehicles,
                'alert_timestamp': datetime.now().isoformat(),
                'requires_rerouting': incident.get('severity_assessed') in ['high', 'severe']
            }
            
            # Publish to incident alerts channel
            self.redis_client.publish('incident_alerts', json.dumps(alert))
            
            # Store incident in Redis for dashboard
            incident_key = f"incident:{incident['incident_id']}"
            self.redis_client.setex(incident_key, 3600, json.dumps(incident))
            
            # If vehicles are affected, publish reroute requests
            if affected_vehicles and alert['requires_rerouting']:
                for vehicle_id in affected_vehicles:
                    reroute_request = {
                        'vehicle_id': vehicle_id,
                        'reason': 'traffic_incident',
                        'incident_id': incident['incident_id'],
                        'incident_location': incident['location'],
                        'priority': 'high' if incident.get('severity_assessed') == 'severe' else 'medium',
                        'timestamp': datetime.now().isoformat()
                    }
                    
                    self.redis_client.publish('reroute_requests', json.dumps(reroute_request))
            
            logger.info(f"Published incident alert for {incident['incident_id']}, affecting {len(affected_vehicles)} vehicles")
            
        except Exception as e:
            logger.error(f"Failed to publish incident alert: {e}")
    
    def _find_affected_vehicles(self, incident: Dict) -> List[str]:
        """Find vehicles that might be affected by an incident"""
        try:
            affected_vehicles = []
            incident_location = incident.get('location', (0, 0))
            
            # Get all active vehicles
            vehicle_keys = self.redis_client.keys("vehicle:*")
            
            for vehicle_key in vehicle_keys:
                try:
                    vehicle_data = self.redis_client.get(vehicle_key)
                    if vehicle_data:
                        vehicle_info = json.loads(vehicle_data)
                        
                        # Check if vehicle is en route
                        if vehicle_info.get('status') != 'en_route':
                            continue
                        
                        # Check if vehicle route passes near incident
                        if self._is_route_affected_by_incident(vehicle_info, incident_location):
                            vehicle_id = vehicle_key.split(':')[1]
                            affected_vehicles.append(vehicle_id)
                            
                except Exception as e:
                    logger.warning(f"Error checking vehicle {vehicle_key}: {e}")
            
            return affected_vehicles
            
        except Exception as e:
            logger.error(f"Error finding affected vehicles: {e}")
            return []
    
    def _is_route_affected_by_incident(self, vehicle_info: Dict, incident_location: Tuple[float, float]) -> bool:
        """Check if a vehicle's route passes near an incident"""
        try:
            route = vehicle_info.get('route', [])
            if not route:
                return False
            
            # Check if any route point is within 2km of incident
            incident_lat, incident_lon = incident_location
            
            for point in route:
                if len(point) >= 2:
                    point_lat, point_lon = point[0], point[1]
                    
                    # Simple distance calculation (approximate)
                    lat_diff = abs(point_lat - incident_lat)
                    lon_diff = abs(point_lon - incident_lon)
                    
                    # Rough conversion: 1 degree ≈ 111km
                    distance_km = ((lat_diff ** 2 + lon_diff ** 2) ** 0.5) * 111
                    
                    if distance_km <= 2.0:  # Within 2km
                        return True
            
            return False
            
        except Exception as e:
            logger.warning(f"Error checking route impact: {e}")
            return False
    
    def _is_new_or_updated_incident(self, incident: Dict) -> bool:
        """Check if incident is new or has been updated"""
        incident_id = incident.get('incident_id')
        
        if incident_id not in self.known_incidents:
            return True
        
        # Check if severity or delay has changed significantly
        old_incident = self.known_incidents[incident_id]
        old_delay = old_incident.get('estimated_delay_minutes', 0)
        new_delay = incident.get('estimated_delay_minutes', 0)
        
        return abs(new_delay - old_delay) > 10  # 10+ minute change
    
    def _cleanup_old_incidents(self):
        """Remove incidents older than 2 hours"""
        cutoff_time = datetime.now() - timedelta(hours=2)
        
        to_remove = []
        for incident_id, incident in self.known_incidents.items():
            try:
                detected_at = datetime.fromisoformat(incident.get('detected_at', ''))
                if detected_at < cutoff_time:
                    to_remove.append(incident_id)
            except Exception:
                # If we can't parse the date, remove it to be safe
                to_remove.append(incident_id)
        
        for incident_id in to_remove:
            del self.known_incidents[incident_id]
            # Also remove from Redis
            self.redis_client.delete(f"incident:{incident_id}")
    
    def _simulate_traffic_incident(self):
        """Simulate a traffic incident for demo purposes"""
        try:
            # Mumbai locations for simulation
            mumbai_locations = [
                (19.0760, 72.8777, "Mumbai Central"),
                (19.1136, 72.8697, "Andheri"),
                (19.0544, 72.8406, "Bandra"),
                (19.0176, 72.8162, "Worli"),
                (19.2183, 72.9781, "Thane")
            ]
            
            location = random.choice(mumbai_locations)
            incident_types = ['accident', 'roadwork', 'congestion', 'breakdown']
            
            simulated_incident = {
                'incident_id': f"SIM_{int(time.time())}_{random.randint(1000, 9999)}",
                'type': random.choice(incident_types),
                'location': (location[0], location[1]),
                'description': f"Simulated {random.choice(incident_types)} near {location[2]}",
                'severity': random.choice(['low', 'medium', 'high']),
                'estimated_delay_minutes': random.randint(5, 45),
                'detected_at': datetime.now().isoformat(),
                'source': 'simulation'
            }
            
            # Store in Redis
            incident_key = f"simulated_incident:{simulated_incident['incident_id']}"
            self.redis_client.setex(incident_key, 1800, json.dumps(simulated_incident))  # 30 min TTL
            
            logger.info(f"Simulated incident: {simulated_incident['incident_id']} at {location[2]}")
            
        except Exception as e:
            logger.error(f"Error simulating incident: {e}")
    
    def _get_simulated_incidents(self, area_bounds: Dict) -> List[Dict]:
        """Get simulated incidents from Redis within area bounds"""
        try:
            simulated_keys = self.redis_client.keys("simulated_incident:*")
            incidents = []
            
            for key in simulated_keys:
                incident_data = self.redis_client.get(key)
                if incident_data:
                    incident = json.loads(incident_data)
                    
                    # Check if incident is within bounds
                    location = incident.get('location', (0, 0))
                    if (area_bounds['south'] <= location[0] <= area_bounds['north'] and
                        area_bounds['west'] <= location[1] <= area_bounds['east']):
                        incidents.append(incident)
            
            return incidents
            
        except Exception as e:
            logger.error(f"Error getting simulated incidents: {e}")
            return []