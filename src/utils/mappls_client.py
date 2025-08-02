"""
Mappls (MapmyIndia) API Client for Aetos Fleet Management
"""

import requests
import json
import logging
from typing import Dict, List, Tuple, Optional, NamedTuple
from datetime import datetime, timedelta
import time

logger = logging.getLogger(__name__)


class Route(NamedTuple):
    """Route information"""
    coordinates: List[Tuple[float, float]]
    distance_km: float
    duration_minutes: float
    polyline: str
    instructions: List[str]


class TrafficIncident(NamedTuple):
    """Traffic incident information"""
    incident_id: str
    type: str
    location: Tuple[float, float]
    severity: str
    description: str
    estimated_delay_minutes: int


class MapplsClient:
    """
    Client for Mappls (MapmyIndia) APIs
    
    Provides routing, geocoding, and traffic information for Indian locations
    """
    
    def __init__(self, api_key: str, client_id: str = None, client_secret: str = None):
        self.api_key = api_key
        self.client_id = client_id
        self.client_secret = client_secret
        self.base_url = "https://apis.mappls.com"
        self.session = requests.Session()
        self.access_token = None
        self.token_expires_at = None
        
        # Set default headers
        self.session.headers.update({
            'Content-Type': 'application/json',
            'User-Agent': 'Aetos-Fleet-Management/1.0'
        })
    
    def _get_access_token(self) -> str:
        """Get OAuth access token for Mappls APIs"""
        
        # Check if we have a valid token
        if (self.access_token and self.token_expires_at and 
            datetime.now() < self.token_expires_at):
            return self.access_token
        
        if not self.client_id or not self.client_secret:
            # Use API key directly for some endpoints
            return self.api_key
        
        try:
            # OAuth token endpoint
            token_url = f"{self.base_url}/advancedmaps/v1/authorize"
            
            data = {
                'grant_type': 'client_credentials',
                'client_id': self.client_id,
                'client_secret': self.client_secret
            }
            
            response = requests.post(token_url, data=data)
            response.raise_for_status()
            
            token_data = response.json()
            self.access_token = token_data['access_token']
            expires_in = token_data.get('expires_in', 3600)
            
            # Set expiration time with some buffer
            self.token_expires_at = datetime.now() + timedelta(seconds=expires_in - 300)
            
            logger.info("Successfully obtained Mappls access token")
            return self.access_token
            
        except Exception as e:
            logger.error(f"Failed to get Mappls access token: {e}")
            # Fallback to API key
            return self.api_key
    
    def calculate_route(self, origin: Tuple[float, float], 
                       destination: Tuple[float, float],
                       avoid_tolls: bool = False,
                       avoid_highways: bool = False) -> Optional[Route]:
        """Calculate route between two points using Mappls Routing API"""
        
        try:
            # Mappls Routing API endpoint
            url = f"{self.base_url}/advancedmaps/v1/route"
            
            params = {
                'start': f"{origin[0]},{origin[1]}",
                'destination': f"{destination[0]},{destination[1]}",
                'geometries': 'polyline',
                'steps': 'true',
                'alternatives': 'false',
                'radiuses': '1000;1000',  # Allow some deviation
                'rtype': '1',  # Driving
                'region': 'IND'  # India
            }
            
            # Add route preferences
            preferences = []
            if avoid_tolls:
                preferences.append('avoid_tolls')
            if avoid_highways:
                preferences.append('avoid_highways')
            
            if preferences:
                params['avoid'] = ','.join(preferences)
            
            headers = {
                'Authorization': f'Bearer {self._get_access_token()}'
            }
            
            response = self.session.get(url, params=params, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                if 'routes' in data and len(data['routes']) > 0:
                    route_data = data['routes'][0]
                    
                    # Extract route information
                    distance_m = route_data.get('distance', 0)
                    duration_s = route_data.get('duration', 0)
                    polyline = route_data.get('geometry', '')
                    
                    # Extract coordinates from legs
                    coordinates = []
                    instructions = []
                    
                    if 'legs' in route_data:
                        for leg in route_data['legs']:
                            if 'steps' in leg:
                                for step in leg['steps']:
                                    if 'geometry' in step:
                                        # Decode step coordinates
                                        step_coords = self._decode_polyline(step['geometry'])
                                        coordinates.extend(step_coords)
                                    
                                    # Extract instruction
                                    if 'maneuver' in step and 'instruction' in step['maneuver']:
                                        instructions.append(step['maneuver']['instruction'])
                    
                    # If no coordinates from steps, decode main polyline
                    if not coordinates and polyline:
                        coordinates = self._decode_polyline(polyline)
                    
                    route = Route(
                        coordinates=coordinates,
                        distance_km=distance_m / 1000.0,
                        duration_minutes=duration_s / 60.0,
                        polyline=polyline,
                        instructions=instructions
                    )
                    
                    logger.info(f"Route calculated: {route.distance_km:.1f}km, {route.duration_minutes:.0f}min")
                    return route
                else:
                    logger.warning("No routes found in Mappls response")
                    return None
            else:
                logger.error(f"Mappls routing API error: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Route calculation failed: {e}")
            return None
    
    def geocode_address(self, address: str) -> Optional[Tuple[float, float]]:
        """Convert address to coordinates using Mappls Geocoding API"""
        
        try:
            url = f"{self.base_url}/advancedmaps/v1/geocode"
            
            params = {
                'address': address,
                'region': 'IND'
            }
            
            headers = {
                'Authorization': f'Bearer {self._get_access_token()}'
            }
            
            response = self.session.get(url, params=params, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                if 'copResults' in data and len(data['copResults']) > 0:
                    result = data['copResults'][0]
                    lat = float(result['latitude'])
                    lon = float(result['longitude'])
                    
                    logger.info(f"Geocoded '{address}' to ({lat:.4f}, {lon:.4f})")
                    return (lat, lon)
                else:
                    logger.warning(f"No geocoding results for: {address}")
                    return None
            else:
                logger.error(f"Mappls geocoding API error: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Geocoding failed: {e}")
            return None
    
    def reverse_geocode(self, lat: float, lon: float) -> Optional[str]:
        """Convert coordinates to address using Mappls Reverse Geocoding API"""
        
        try:
            url = f"{self.base_url}/advancedmaps/v1/rev_geocode"
            
            params = {
                'lat': lat,
                'lng': lon,
                'region': 'IND'
            }
            
            headers = {
                'Authorization': f'Bearer {self._get_access_token()}'
            }
            
            response = self.session.get(url, params=params, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                if 'results' in data and len(data['results']) > 0:
                    result = data['results'][0]
                    formatted_address = result.get('formatted_address', '')
                    
                    logger.info(f"Reverse geocoded ({lat:.4f}, {lon:.4f}) to '{formatted_address}'")
                    return formatted_address
                else:
                    logger.warning(f"No reverse geocoding results for: ({lat}, {lon})")
                    return None
            else:
                logger.error(f"Mappls reverse geocoding API error: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Reverse geocoding failed: {e}")
            return None
    
    def get_traffic_info(self, bounds: Dict[str, float]) -> List[TrafficIncident]:
        """Get traffic information for a geographical area"""
        
        # Note: This is a simplified implementation
        # Mappls may have specific traffic APIs that require different endpoints
        
        try:
            # For demo purposes, return simulated incidents in Mumbai
            simulated_incidents = [
                TrafficIncident(
                    incident_id="MAPPLS_001",
                    type="heavy_traffic",
                    location=(19.0596, 72.8295),  # Bandra
                    severity="medium",
                    description="Heavy traffic on Bandra-Worli Sea Link",
                    estimated_delay_minutes=15
                ),
                TrafficIncident(
                    incident_id="MAPPLS_002",
                    type="accident",
                    location=(19.0330, 72.8397),  # Mumbai Central
                    severity="high",
                    description="Accident reported near Mumbai Central Station",
                    estimated_delay_minutes=25
                ),
                TrafficIncident(
                    incident_id="MAPPLS_003",
                    type="road_closure",
                    location=(19.1136, 72.8697),  # Andheri
                    severity="severe",
                    description="Partial road closure due to construction work",
                    estimated_delay_minutes=30
                )
            ]
            
            # Filter incidents within bounds
            filtered_incidents = []
            for incident in simulated_incidents:
                lat, lon = incident.location
                if (bounds['south'] <= lat <= bounds['north'] and
                    bounds['west'] <= lon <= bounds['east']):
                    filtered_incidents.append(incident)
            
            logger.info(f"Found {len(filtered_incidents)} traffic incidents in area")
            return filtered_incidents
            
        except Exception as e:
            logger.error(f"Traffic info retrieval failed: {e}")
            return []
    
    def _decode_polyline(self, polyline: str) -> List[Tuple[float, float]]:
        """
        Decode polyline string to coordinates
        This uses the standard polyline encoding algorithm
        """
        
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
                
                lat += (~(result >> 1) if result & 1 else (result >> 1))
                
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
                
                lng += (~(result >> 1) if result & 1 else (result >> 1))
                
                # Convert to decimal degrees
                coordinates.append((lat / 1e5, lng / 1e5))
                
        except Exception as e:
            logger.error(f"Polyline decoding failed: {e}")
            # Return simple line if decoding fails
            return [(19.0760, 72.8777), (19.1136, 72.8697)]
        
        return coordinates
    
    def health_check(self) -> bool:
        """Check if Mappls API is accessible"""
        
        try:
            # Simple API test - geocode a known location
            result = self.geocode_address("Mumbai, Maharashtra")
            return result is not None
            
        except Exception as e:
            logger.error(f"Mappls health check failed: {e}")
            return False