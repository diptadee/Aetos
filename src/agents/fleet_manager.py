"""
Fleet Manager Agent - Coordinates overall fleet operations and vehicle assignments
"""

from crewai import Agent, Task, Crew
from typing import Dict, List, Optional, Tuple
import redis
import json
from datetime import datetime, timedelta
import logging
import threading
import time
import sys
import os

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))
from src.utils.mappls_client import MapplsClient

logger = logging.getLogger(__name__)


class FleetManagerAgent:
    """
    Fleet Manager Agent responsible for:
    - Vehicle assignment and coordination
    - Overall fleet status monitoring
    - Decision making for route changes
    """
    
    def __init__(self, redis_client: redis.Redis):
        self.redis_client = redis_client
        self.fleet_stats = {
            'total_vehicles': 0,
            'active_vehicles': 0,
            'idle_vehicles': 0,
            'total_routes_assigned': 0,
            'total_reroutes': 0,
            'last_updated': datetime.now().isoformat()
        }
        
        self.agent = Agent(
            role="Fleet Manager",
            goal="Coordinate and optimize fleet operations across the Mumbai Metropolitan Region",
            backstory="You are an experienced logistics coordinator with deep knowledge of Mumbai traffic patterns and fleet management best practices.",
            verbose=True,
            allow_delegation=True
        )
        
        # Set up subscriptions for handling requests
        self._setup_subscriptions()
    
    def _setup_subscriptions(self):
        """Set up Redis subscriptions for handling various requests"""
        try:
            # Subscribe to relevant channels
            pubsub = self.redis_client.pubsub()
            pubsub.subscribe('reroute_requests')
            pubsub.subscribe('vehicle_assignments')
            pubsub.subscribe('incident_alerts')
            
            logger.info("Fleet Manager Agent subscriptions set up")
        except Exception as e:
            logger.error(f"Failed to set up subscriptions: {e}")
    
    def get_fleet_status(self) -> Dict:
        """Get current status of all vehicles in the fleet"""
        try:
            fleet_status = {
                'vehicles': {},
                'summary': {
                    'total_vehicles': 0,
                    'active_vehicles': 0,
                    'idle_vehicles': 0,
                    'delayed_vehicles': 0
                },
                'incidents': [],
                'last_updated': datetime.now().isoformat()
            }
            
            # Get all vehicles from Redis
            vehicle_keys = self.redis_client.keys("vehicle:*")
            
            for vehicle_key in vehicle_keys:
                try:
                    vehicle_data = self.redis_client.get(vehicle_key)
                    if vehicle_data:
                        vehicle_info = json.loads(vehicle_data)
                        vehicle_id = vehicle_key.split(':')[1]
                        
                        fleet_status['vehicles'][vehicle_id] = vehicle_info
                        
                        # Update summary counts
                        fleet_status['summary']['total_vehicles'] += 1
                        
                        status = vehicle_info.get('status', 'unknown')
                        if status == 'en_route':
                            fleet_status['summary']['active_vehicles'] += 1
                        elif status == 'idle':
                            fleet_status['summary']['idle_vehicles'] += 1
                        elif status == 'delayed':
                            fleet_status['summary']['delayed_vehicles'] += 1
                            
                except Exception as e:
                    logger.warning(f"Error processing vehicle {vehicle_key}: {e}")
            
            # Get active incidents
            incident_keys = self.redis_client.keys("incident:*")
            for incident_key in incident_keys:
                try:
                    incident_data = self.redis_client.get(incident_key)
                    if incident_data:
                        incident = json.loads(incident_data)
                        fleet_status['incidents'].append(incident)
                except Exception as e:
                    logger.warning(f"Error processing incident {incident_key}: {e}")
            
            # Update internal stats
            self.fleet_stats.update(fleet_status['summary'])
            self.fleet_stats['last_updated'] = datetime.now().isoformat()
            
            logger.info(f"Fleet status: {fleet_status['summary']['total_vehicles']} vehicles, "
                       f"{fleet_status['summary']['active_vehicles']} active")
            
            return fleet_status
            
        except Exception as e:
            logger.error(f"Failed to get fleet status: {e}")
            return {
                'vehicles': {},
                'summary': {'total_vehicles': 0, 'active_vehicles': 0, 'idle_vehicles': 0, 'delayed_vehicles': 0},
                'incidents': [],
                'error': str(e),
                'last_updated': datetime.now().isoformat()
            }
    
    def assign_route(self, vehicle_id: str, origin: Tuple[float, float], destination: Tuple[float, float]) -> Dict:
        """Assign a route to a specific vehicle"""
        try:
            logger.info(f"Assigning route to vehicle {vehicle_id}: {origin} -> {destination}")
            
            # Request route calculation from Route Planner
            route_request = {
                'vehicle_id': vehicle_id,
                'origin': origin,
                'destination': destination,
                'priority': 'normal',
                'requested_at': datetime.now().isoformat()
            }
            
            # Publish route request
            self.redis_client.publish('route_requests', json.dumps(route_request))
            
            # Update vehicle status to show route assignment in progress
            vehicle_key = f"vehicle:{vehicle_id}"
            vehicle_data = self.redis_client.get(vehicle_key)
            
            if vehicle_data:
                vehicle_info = json.loads(vehicle_data)
                vehicle_info['status'] = 'route_assignment_pending'
                vehicle_info['destination'] = destination
                vehicle_info['route_requested_at'] = datetime.now().isoformat()
                
                self.redis_client.set(vehicle_key, json.dumps(vehicle_info))
            
            # Update stats
            self.fleet_stats['total_routes_assigned'] += 1
            
            assignment_result = {
                'vehicle_id': vehicle_id,
                'status': 'route_requested',
                'origin': origin,
                'destination': destination,
                'requested_at': datetime.now().isoformat()
            }
            
            logger.info(f"Route assignment requested for vehicle {vehicle_id}")
            return assignment_result
            
        except Exception as e:
            logger.error(f"Route assignment failed for vehicle {vehicle_id}: {e}")
            return {
                'vehicle_id': vehicle_id,
                'status': 'assignment_failed',
                'error': str(e),
                'requested_at': datetime.now().isoformat()
            }
    
    def handle_reroute_request(self, reroute_data: Dict) -> Dict:
        """Handle rerouting request due to traffic incident"""
        try:
            vehicle_id = reroute_data.get('vehicle_id')
            incident_id = reroute_data.get('incident_id')
            incident_location = reroute_data.get('incident_location')
            priority = reroute_data.get('priority', 'medium')
            
            logger.info(f"Handling reroute request for vehicle {vehicle_id} due to incident {incident_id}")
            
            # Get current vehicle information
            vehicle_key = f"vehicle:{vehicle_id}"
            vehicle_data = self.redis_client.get(vehicle_key)
            
            if not vehicle_data:
                return {
                    'vehicle_id': vehicle_id,
                    'status': 'vehicle_not_found',
                    'error': f'Vehicle {vehicle_id} not found'
                }
            
            vehicle_info = json.loads(vehicle_data)
            current_position = vehicle_info.get('current_position')
            destination = vehicle_info.get('destination')
            
            if not current_position or not destination:
                return {
                    'vehicle_id': vehicle_id,
                    'status': 'insufficient_data',
                    'error': 'Vehicle position or destination not available'
                }
            
            # Request new route avoiding incident area
            reroute_request = {
                'vehicle_id': vehicle_id,
                'origin': current_position,
                'destination': destination,
                'avoid_incident': {
                    'location': incident_location,
                    'radius_km': 2.0
                },
                'priority': 'high',  # Reroutes get high priority
                'reason': 'traffic_incident',
                'incident_id': incident_id,
                'requested_at': datetime.now().isoformat()
            }
            
            # Publish reroute request to Route Planner
            self.redis_client.publish('route_requests', json.dumps(reroute_request))
            
            # Update vehicle status
            vehicle_info['status'] = 'rerouting'
            vehicle_info['reroute_reason'] = 'traffic_incident'
            vehicle_info['reroute_requested_at'] = datetime.now().isoformat()
            vehicle_info['incident_id'] = incident_id
            
            self.redis_client.set(vehicle_key, json.dumps(vehicle_info))
            
            # Update stats
            self.fleet_stats['total_reroutes'] += 1
            
            # Publish fleet update
            fleet_update = {
                'type': 'vehicle_reroute',
                'vehicle_id': vehicle_id,
                'incident_id': incident_id,
                'priority': priority,
                'timestamp': datetime.now().isoformat()
            }
            
            self.redis_client.publish('fleet_updates', json.dumps(fleet_update))
            
            reroute_result = {
                'vehicle_id': vehicle_id,
                'status': 'reroute_requested',
                'incident_id': incident_id,
                'priority': priority,
                'requested_at': datetime.now().isoformat()
            }
            
            logger.info(f"Reroute requested for vehicle {vehicle_id} due to incident {incident_id}")
            return reroute_result
            
        except Exception as e:
            logger.error(f"Reroute handling failed: {e}")
            return {
                'vehicle_id': reroute_data.get('vehicle_id'),
                'status': 'reroute_failed',
                'error': str(e),
                'requested_at': datetime.now().isoformat()
            }
    
    def handle_incident_alert(self, alert_data: Dict) -> Dict:
        """Handle incoming incident alert and determine response"""
        try:
            incident = alert_data.get('incident', {})
            affected_vehicles = alert_data.get('affected_vehicles', [])
            requires_rerouting = alert_data.get('requires_rerouting', False)
            
            incident_id = incident.get('incident_id')
            severity = incident.get('severity_assessed', 'unknown')
            
            logger.info(f"Processing incident alert {incident_id} with severity {severity}, "
                       f"affecting {len(affected_vehicles)} vehicles")
            
            responses = []
            
            if requires_rerouting and affected_vehicles:
                # Process rerouting for each affected vehicle
                for vehicle_id in affected_vehicles:
                    reroute_data = {
                        'vehicle_id': vehicle_id,
                        'incident_id': incident_id,
                        'incident_location': incident.get('location'),
                        'priority': 'high' if severity == 'severe' else 'medium'
                    }
                    
                    reroute_result = self.handle_reroute_request(reroute_data)
                    responses.append(reroute_result)
            
            # Log fleet management decision
            decision_log = {
                'incident_id': incident_id,
                'severity': severity,
                'affected_vehicles_count': len(affected_vehicles),
                'rerouting_initiated': requires_rerouting,
                'responses': responses,
                'decision_timestamp': datetime.now().isoformat()
            }
            
            # Store decision log
            log_key = f"decision_log:{incident_id}"
            self.redis_client.setex(log_key, 3600, json.dumps(decision_log))
            
            return {
                'incident_id': incident_id,
                'action_taken': 'rerouting_initiated' if requires_rerouting else 'monitoring',
                'affected_vehicles': len(affected_vehicles),
                'responses': responses,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Incident alert handling failed: {e}")
            return {
                'status': 'error',
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
    
    def optimize_fleet_assignments(self) -> Dict:
        """Optimize fleet assignments based on current conditions"""
        try:
            logger.info("Starting fleet optimization analysis")
            
            fleet_status = self.get_fleet_status()
            idle_vehicles = []
            delayed_vehicles = []
            
            # Identify vehicles that need attention
            for vehicle_id, vehicle_info in fleet_status['vehicles'].items():
                status = vehicle_info.get('status')
                
                if status == 'idle':
                    idle_vehicles.append(vehicle_id)
                elif status == 'delayed' or vehicle_info.get('traffic_delay_minutes', 0) > 30:
                    delayed_vehicles.append(vehicle_id)
            
            optimization_actions = []
            
            # Suggest reassignments for heavily delayed vehicles
            for vehicle_id in delayed_vehicles:
                action = {
                    'vehicle_id': vehicle_id,
                    'action': 'investigate_reroute',
                    'reason': 'excessive_delay',
                    'recommended_at': datetime.now().isoformat()
                }
                optimization_actions.append(action)
            
            optimization_result = {
                'idle_vehicles': len(idle_vehicles),
                'delayed_vehicles': len(delayed_vehicles),
                'optimization_actions': optimization_actions,
                'recommendations': self._generate_fleet_recommendations(fleet_status),
                'analyzed_at': datetime.now().isoformat()
            }
            
            logger.info(f"Fleet optimization complete: {len(optimization_actions)} actions recommended")
            return optimization_result
            
        except Exception as e:
            logger.error(f"Fleet optimization failed: {e}")
            return {
                'status': 'error',
                'error': str(e),
                'analyzed_at': datetime.now().isoformat()
            }
    
    def _generate_fleet_recommendations(self, fleet_status: Dict) -> List[str]:
        """Generate operational recommendations based on fleet status"""
        recommendations = []
        summary = fleet_status.get('summary', {})
        
        total_vehicles = summary.get('total_vehicles', 0)
        active_vehicles = summary.get('active_vehicles', 0)
        idle_vehicles = summary.get('idle_vehicles', 0)
        delayed_vehicles = summary.get('delayed_vehicles', 0)
        
        if total_vehicles == 0:
            recommendations.append("No vehicles detected. Initialize vehicle fleet.")
            return recommendations
        
        # Utilization analysis
        if idle_vehicles > total_vehicles * 0.3:
            recommendations.append("High number of idle vehicles. Consider assigning more deliveries.")
        
        if delayed_vehicles > total_vehicles * 0.2:
            recommendations.append("Significant delays detected. Review route efficiency and traffic patterns.")
        
        if active_vehicles == 0 and idle_vehicles > 0:
            recommendations.append("All vehicles idle. Consider initiating delivery assignments.")
        
        # Incident impact analysis
        incidents = fleet_status.get('incidents', [])
        high_severity_incidents = [i for i in incidents if i.get('severity_assessed') in ['high', 'severe']]
        
        if high_severity_incidents:
            recommendations.append(f"{len(high_severity_incidents)} high-severity incidents detected. Monitor for fleet impact.")
        
        if not recommendations:
            recommendations.append("Fleet operating normally. Continue monitoring.")
        
        return recommendations
    
    def get_performance_metrics(self) -> Dict:
        """Get fleet performance metrics"""
        try:
            current_time = datetime.now()
            
            # Basic fleet stats
            fleet_status = self.get_fleet_status()
            
            # Calculate efficiency metrics
            metrics = {
                'fleet_utilization': self._calculate_fleet_utilization(fleet_status),
                'average_delay_minutes': self._calculate_average_delay(fleet_status),
                'reroute_frequency': self.fleet_stats.get('total_reroutes', 0),
                'incident_response_rate': self._calculate_incident_response_rate(),
                'vehicle_summary': fleet_status['summary'],
                'calculated_at': current_time.isoformat()
            }
            
            return metrics
            
        except Exception as e:
            logger.error(f"Performance metrics calculation failed: {e}")
            return {
                'status': 'error',
                'error': str(e),
                'calculated_at': datetime.now().isoformat()
            }
    
    def _calculate_fleet_utilization(self, fleet_status: Dict) -> float:
        """Calculate fleet utilization percentage"""
        summary = fleet_status.get('summary', {})
        total = summary.get('total_vehicles', 0)
        active = summary.get('active_vehicles', 0)
        
        return (active / total * 100) if total > 0 else 0.0
    
    def _calculate_average_delay(self, fleet_status: Dict) -> float:
        """Calculate average delay across all vehicles"""
        vehicles = fleet_status.get('vehicles', {})
        delays = []
        
        for vehicle_info in vehicles.values():
            delay = vehicle_info.get('traffic_delay_minutes', 0)
            if delay > 0:
                delays.append(delay)
        
        return sum(delays) / len(delays) if delays else 0.0
    
    def _calculate_incident_response_rate(self) -> float:
        """Calculate incident response efficiency"""
        # This would be calculated based on how quickly reroutes happen after incidents
        # For now, return a placeholder based on total reroutes
        total_reroutes = self.fleet_stats.get('total_reroutes', 0)
        return min(total_reroutes * 10, 100)  # Simplified metric