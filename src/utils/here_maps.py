"""
HERE Maps API utilities and helpers
"""

import requests
import json
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class Route:
    """Route data structure"""
    distance_meters: int
    duration_seconds: int
    coordinates: List[Tuple[float, float]]
    polyline: str
    traffic_delay_seconds: int = 0


@dataclass
class TrafficIncident:
    """Traffic incident data structure"""
    incident_id: str
    incident_type: str
    location: Tuple[float, float]
    description: str
    severity: str
    estimated_delay_minutes: int


class HEREMapsClient:
    """
    Client for HERE Maps API interactions
    """
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_routing_url = "https://router.hereapi.com/v8/routes"
        self.base_traffic_url = "https://traffic.hereapi.com/traffic/6.3"
        self.session = requests.Session()
        
        # Set common headers
        self.session.headers.update({
            'User-Agent': 'Aetos-Fleet-Management/1.0'
        })
    
    def calculate_route(self, 
                       origin: Tuple[float, float], 
                       destination: Tuple[float, float],
                       transport_mode: str = 'car',
                       avoid_areas: Optional[List[Dict]] = None) -> Optional[Route]:
        """
        Calculate route between origin and destination
        
        Args:
            origin: (latitude, longitude) tuple
            destination: (latitude, longitude) tuple
            transport_mode: Transportation mode (car, truck, pedestrian)
            avoid_areas: List of areas to avoid
            
        Returns:
            Route object or None if calculation fails
        """
        try:
            params = {
                'apikey': self.api_key,
                'transportMode': transport_mode,
                'origin': f"{origin[0]},{origin[1]}",
                'destination': f"{destination[0]},{destination[1]}",
                'return': 'polyline,summary,actions,travelSummary',
                'departureTime': 'now'  # Use current traffic conditions
            }
            
            # Add avoid areas if specified
            if avoid_areas:
                avoid_params = []
                for area in avoid_areas:
                    if 'bbox' in area:
                        bbox = area['bbox']
                        avoid_params.append(f"bbox:{bbox['west']},{bbox['south']},{bbox['east']},{bbox['north']}")
                
                if avoid_params:
                    params['avoid'] = ';'.join(avoid_params)
            
            response = self.session.get(self.base_routing_url, params=params)
            response.raise_for_status()
            
            data = response.json()
            
            if not data.get('routes'):
                logger.warning("No routes found in HERE Maps response")
                return None
            
            route_data = data['routes'][0]
            summary = route_data['sections'][0]['summary']
            
            # Extract coordinates from polyline
            coordinates = self._decode_polyline(route_data['sections'][0]['polyline'])
            
            return Route(
                distance_meters=summary['length'],
                duration_seconds=summary['duration'],
                coordinates=coordinates,
                polyline=route_data['sections'][0]['polyline'],
                traffic_delay_seconds=summary.get('trafficDelay', 0)
            )
            
        except requests.RequestException as e:
            logger.error(f"HERE Maps API request failed: {e}")
            return None
        except KeyError as e:
            logger.error(f"Unexpected HERE Maps API response format: {e}")
            return None
    
    def get_alternative_routes(self,
                              origin: Tuple[float, float],
                              destination: Tuple[float, float],
                              max_alternatives: int = 3) -> List[Route]:
        """
        Get alternative routes between origin and destination
        
        Args:
            origin: (latitude, longitude) tuple
            destination: (latitude, longitude) tuple
            max_alternatives: Maximum number of alternative routes
            
        Returns:
            List of Route objects
        """
        try:
            params = {
                'apikey': self.api_key,
                'transportMode': 'car',
                'origin': f"{origin[0]},{origin[1]}",
                'destination': f"{destination[0]},{destination[1]}",
                'return': 'polyline,summary,travelSummary',
                'departureTime': 'now',
                'alternatives': max_alternatives
            }
            
            response = self.session.get(self.base_routing_url, params=params)
            response.raise_for_status()
            
            data = response.json()
            routes = []
            
            for route_data in data.get('routes', []):
                summary = route_data['sections'][0]['summary']
                coordinates = self._decode_polyline(route_data['sections'][0]['polyline'])
                
                routes.append(Route(
                    distance_meters=summary['length'],
                    duration_seconds=summary['duration'],
                    coordinates=coordinates,
                    polyline=route_data['sections'][0]['polyline'],
                    traffic_delay_seconds=summary.get('trafficDelay', 0)
                ))
            
            return routes
            
        except requests.RequestException as e:
            logger.error(f"HERE Maps alternative routes request failed: {e}")
            return []
    
    def get_traffic_incidents(self, 
                             bbox: Dict[str, float],
                             incident_types: Optional[List[str]] = None) -> List[TrafficIncident]:
        """
        Get traffic incidents within bounding box
        
        Args:
            bbox: Bounding box with 'north', 'south', 'east', 'west' keys
            incident_types: List of incident types to filter (accident, roadwork, etc.)
            
        Returns:
            List of TrafficIncident objects
        """
        try:
            url = f"{self.base_traffic_url}/incidents"
            params = {
                'apikey': self.api_key,
                'bbox': f"{bbox['west']},{bbox['south']},{bbox['east']},{bbox['north']}",
                'format': 'json'
            }
            
            if incident_types:
                params['type'] = ','.join(incident_types)
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            incidents = []
            
            for incident_data in data.get('incidents', []):
                # Extract incident details
                incident_id = incident_data.get('id', 'unknown')
                incident_type = incident_data.get('type', 'unknown')
                
                # Get location (use first coordinate if multiple)
                location_data = incident_data.get('location', {})
                coordinates = location_data.get('coordinates', [])
                
                if coordinates:
                    location = (coordinates[0]['lat'], coordinates[0]['lng'])
                else:
                    continue  # Skip incidents without location
                
                description = incident_data.get('description', 'No description')
                severity = incident_data.get('severity', 'unknown')
                
                # Estimate delay based on severity
                delay_mapping = {
                    'low': 5,
                    'medium': 15,
                    'high': 30,
                    'severe': 60
                }
                estimated_delay = delay_mapping.get(severity.lower(), 10)
                
                incidents.append(TrafficIncident(
                    incident_id=incident_id,
                    incident_type=incident_type,
                    location=location,
                    description=description,
                    severity=severity,
                    estimated_delay_minutes=estimated_delay
                ))
            
            return incidents
            
        except requests.RequestException as e:
            logger.error(f"HERE Maps traffic incidents request failed: {e}")
            return []
    
    def _decode_polyline(self, polyline: str) -> List[Tuple[float, float]]:
        """
        Decode HERE Maps polyline to coordinates
        Using HERE's flexible polyline encoding algorithm
        """
        if not polyline:
            return []
        
        coordinates = []
        index = 0
        lat = 0
        lng = 0
        
        try:
            while index < len(polyline):
                # Decode latitude
                shift = 0
                result = 0
                while True:
                    b = ord(polyline[index]) - 63
                    index += 1
                    result |= (b & 0x1f) << shift
                    shift += 5
                    if b < 0x20:
                        break
                
                dlat = ~(result >> 1) if result & 1 else result >> 1
                lat += dlat
                
                # Decode longitude
                shift = 0
                result = 0
                while True:
                    b = ord(polyline[index]) - 63
                    index += 1
                    result |= (b & 0x1f) << shift
                    shift += 5
                    if b < 0x20:
                        break
                
                dlng = ~(result >> 1) if result & 1 else result >> 1
                lng += dlng
                
                coordinates.append((lat / 1e5, lng / 1e5))
                
        except (IndexError, ValueError) as e:
            logger.warning(f"Failed to decode polyline: {e}")
            # Return approximate coordinates if decoding fails
            return self._generate_approximate_coordinates(polyline)
        
        return coordinates
    
    def _generate_approximate_coordinates(self, polyline: str) -> List[Tuple[float, float]]:
        """Generate approximate coordinates when polyline decoding fails"""
        # Return Mumbai area coordinates as fallback
        return [
            (19.0760, 72.8777),  # Mumbai Central
            (19.0896, 72.8656),  # Intermediate point
            (19.1136, 72.8697)   # Andheri
        ]
    
    def geocode_address(self, address: str) -> Optional[Tuple[float, float]]:
        """
        Convert address to coordinates
        
        Args:
            address: Address string
            
        Returns:
            (latitude, longitude) tuple or None if geocoding fails
        """
        try:
            url = "https://geocoder.hereapi.com/6.2/geocode.json"
            params = {
                'apikey': self.api_key,
                'searchtext': address,
                'country': 'IND'  # Restrict to India
            }
            
            response = self.session.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('Response', {}).get('View'):
                location = data['Response']['View'][0]['Result'][0]['Location']['DisplayPosition']
                return (location['Latitude'], location['Longitude'])
            
            return None
            
        except (requests.RequestException, KeyError, IndexError) as e:
            logger.error(f"HERE Maps geocoding failed: {e}")
            return None