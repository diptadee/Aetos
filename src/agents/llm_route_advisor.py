"""
LLM-powered Route Advisor Agent
"""

import openai
from typing import Dict, List, Optional
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class LLMRouteAdvisor:
    """
    LLM-powered agent that provides intelligent route recommendations
    based on historical data, weather, events, and traffic patterns
    """
    
    def __init__(self, openai_api_key: str):
        self.client = openai.OpenAI(api_key=openai_api_key)
    
    def analyze_route_optimization(self, route_data: Dict, traffic_history: List[Dict], 
                                 weather_data: Dict = None) -> Dict:
        """Get LLM-powered route optimization recommendations"""
        
        prompt = f"""
        You are an expert logistics route optimizer for Mumbai's traffic conditions.
        
        Current Route Data:
        - Origin: {route_data.get('origin')}
        - Destination: {route_data.get('destination')}
        - Current Duration: {route_data.get('duration_minutes')} minutes
        - Distance: {route_data.get('distance_km')} km
        - Traffic Delay: {route_data.get('traffic_delay_minutes')} minutes
        
        Historical Traffic Patterns (last 7 days):
        {json.dumps(traffic_history[-7:], indent=2)}
        
        Weather: {weather_data.get('condition', 'Clear') if weather_data else 'Unknown'}
        Time: {datetime.now().strftime('%H:%M on %A')}
        
        Analyze this route and provide:
        1. Risk assessment (1-10 scale)
        2. Optimization suggestions
        3. Alternative time slots if current time is problematic
        4. Specific Mumbai traffic considerations
        5. Confidence level in recommendations
        
        Respond in JSON format:
        {{
            "risk_score": 1-10,
            "optimization_suggestions": ["suggestion1", "suggestion2"],
            "alternative_times": ["09:30-10:00", "14:00-15:00"],
            "mumbai_specific_insights": ["insight1", "insight2"],
            "confidence_level": "high/medium/low",
            "reasoning": "detailed explanation"
        }}
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are an expert Mumbai traffic and logistics optimizer."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1000
            )
            
            result = json.loads(response.choices[0].message.content)
            result['generated_at'] = datetime.now().isoformat()
            
            logger.info(f"LLM route analysis complete. Risk score: {result.get('risk_score')}")
            return result
            
        except Exception as e:
            logger.error(f"LLM route analysis failed: {e}")
            return {
                "error": str(e),
                "risk_score": 5,
                "confidence_level": "low"
            }
    
    def generate_incident_response_strategy(self, incident: Dict, affected_vehicles: List[Dict]) -> Dict:
        """Generate intelligent incident response strategy"""
        
        prompt = f"""
        Traffic Incident in Mumbai:
        - Type: {incident.get('type')}
        - Location: {incident.get('location')} 
        - Severity: {incident.get('severity')}
        - Description: {incident.get('description')}
        - Estimated Delay: {incident.get('estimated_delay_minutes')} minutes
        
        Affected Vehicles: {len(affected_vehicles)} vehicles
        Vehicle Details: {json.dumps([{'id': v.get('id'), 'status': v.get('status'), 
                                     'progress': v.get('current_route_index', 0)} 
                                    for v in affected_vehicles], indent=2)}
        
        As a Mumbai logistics expert, provide:
        1. Immediate action priorities (1-3 most critical)
        2. Vehicle-specific recommendations
        3. Expected impact duration
        4. Alternative routing strategies
        5. Customer communication suggestions
        
        JSON Response:
        {{
            "immediate_actions": ["action1", "action2"],
            "vehicle_strategies": {{"vehicle_id": "specific_recommendation"}},
            "impact_duration_minutes": estimated_minutes,
            "alternative_strategies": ["strategy1", "strategy2"],
            "customer_communication": "suggested message template",
            "severity_assessment": "low/medium/high/critical"
        }}
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are a Mumbai logistics crisis management expert."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=1200
            )
            
            result = json.loads(response.choices[0].message.content)
            result['generated_at'] = datetime.now().isoformat()
            
            return result
            
        except Exception as e:
            logger.error(f"LLM incident response generation failed: {e}")
            return {"error": str(e)}
    
    def optimize_fleet_deployment_strategy(self, fleet_data: Dict, demand_forecast: Dict) -> Dict:
        """Generate strategic fleet deployment recommendations"""
        
        prompt = f"""
        Mumbai Fleet Optimization Analysis:
        
        Current Fleet Status:
        - Total Vehicles: {fleet_data.get('total_vehicles')}  
        - Active: {fleet_data.get('active_vehicles')}
        - Idle: {fleet_data.get('idle_vehicles')}
        - Delayed: {fleet_data.get('delayed_vehicles')}
        - Average Utilization: {fleet_data.get('utilization_percent')}%
        
        Demand Forecast:
        {json.dumps(demand_forecast, indent=2)}
        
        Time: {datetime.now().strftime('%H:%M on %A')}
        
        Provide strategic recommendations for:
        1. Optimal vehicle positioning for next 4 hours
        2. Demand-supply gap analysis
        3. Revenue optimization opportunities  
        4. Risk mitigation strategies
        5. KPI improvement suggestions
        
        JSON Response:
        {{
            "positioning_strategy": {{"area": "vehicle_count_recommendation"}},
            "demand_gap_analysis": "analysis",
            "revenue_opportunities": ["opportunity1", "opportunity2"],
            "risk_mitigation": ["risk1_mitigation", "risk2_mitigation"],
            "kpi_improvements": {{"metric": "improvement_suggestion"}},
            "confidence_score": 1-10
        }}
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are a Mumbai fleet operations strategist and business analyst."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.4,
                max_tokens=1500
            )
            
            result = json.loads(response.choices[0].message.content)
            return result
            
        except Exception as e:
            logger.error(f"LLM fleet optimization failed: {e}")
            return {"error": str(e)}