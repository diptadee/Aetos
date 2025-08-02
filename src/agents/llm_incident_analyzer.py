"""
LLM-powered Incident Analysis and Prediction
"""

from typing import Dict, List, Optional
import json
import logging
from datetime import datetime, timedelta
import sys
import os

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))
from src.utils.huggingface_client import HuggingFaceClient

logger = logging.getLogger(__name__)


class LLMIncidentAnalyzer:
    """
    Uses LLM to analyze traffic incidents and predict their impact
    """
    
    def __init__(self, huggingface_api_key: str, model_name: str = "microsoft/DialoGPT-medium"):
        self.client = HuggingFaceClient(huggingface_api_key, model_name)
    
    def analyze_incident_impact(self, incident: Dict, historical_data: List[Dict], 
                              weather_data: Dict = None) -> Dict:
        """Analyze incident impact using historical patterns and current conditions"""
        
        prompt = f"""
        Analyze this Mumbai traffic incident and predict its impact:
        
        Current Incident:
        - Type: {incident.get('type')}
        - Location: {incident.get('location')} 
        - Time: {datetime.now().strftime('%H:%M on %A')}
        - Initial Severity: {incident.get('severity')}
        - Description: {incident.get('description')}
        
        Historical Similar Incidents (last 30 days):
        {json.dumps(historical_data[-10:], indent=2)}
        
        Weather: {weather_data.get('condition', 'Clear') if weather_data else 'Unknown'}
        
        Provide detailed analysis:
        1. Predicted duration (minutes)
        2. Impact radius (km) 
        3. Affected roads/areas
        4. Peak impact time
        5. Ripple effects on surrounding traffic
        6. Recommended response actions
        7. Business impact assessment
        
        JSON Response:
        {{
            "predicted_duration_minutes": number,
            "impact_radius_km": number,
            "affected_areas": ["area1", "area2"],
            "peak_impact_time": "HH:MM",
            "ripple_effects": ["effect1", "effect2"],
            "recommended_actions": [
                {{"action": "description", "priority": "high/medium/low", "timeline": "immediate/15min/1hour"}}
            ],
            "business_impact": {{
                "estimated_delay_minutes": number,
                "affected_deliveries": number,
                "cost_impact_rupees": number
            }},
            "confidence_level": "high/medium/low",
            "similar_incidents_analysis": "pattern analysis from historical data"
        }}
        """
        
        try:
            # Use Hugging Face for incident analysis
            response = self.client.chat_completion([
                {"role": "system", "content": "You are a Mumbai traffic incident analysis expert."},
                {"role": "user", "content": prompt}
            ])
            
            # Since Hugging Face may not return JSON, create a structured response
            result = {
                "predicted_duration_minutes": self._extract_duration(response, incident),
                "impact_radius_km": self._extract_radius(response, incident),
                "affected_areas": self._extract_areas(response),
                "confidence_level": "medium",
                "analysis_text": response,
                "analysis_timestamp": datetime.now().isoformat(),
                "incident_id": incident.get('incident_id'),
                "business_impact": {
                    "estimated_delay_minutes": self._extract_duration(response, incident),
                    "affected_deliveries": 3,
                    "cost_impact_rupees": 5000
                }
            }
            
            logger.info(f"Incident analysis complete for {incident.get('incident_id')}: "
                       f"{result.get('predicted_duration_minutes')}min duration")
            
            return result
            
        except Exception as e:
            logger.error(f"Incident analysis failed: {e}")
            return {
                "error": str(e),
                "predicted_duration_minutes": 30,
                "confidence_level": "low"
            }
    
    def _extract_duration(self, response_text: str, incident: Dict) -> int:
        """Extract predicted duration from response text"""
        try:
            # Look for numbers followed by "minute" or "min"
            import re
            duration_match = re.search(r'(\d+)\s*(?:minute|min)', response_text.lower())
            if duration_match:
                return int(duration_match.group(1))
            
            # Fallback based on incident type
            incident_type = incident.get('type', '').lower()
            if 'accident' in incident_type:
                return 45
            elif 'closure' in incident_type:
                return 90
            elif 'congestion' in incident_type:
                return 20
            else:
                return 30
        except:
            return 30
    
    def _extract_radius(self, response_text: str, incident: Dict) -> float:
        """Extract impact radius from response text"""
        try:
            import re
            radius_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:km|kilometer)', response_text.lower())
            if radius_match:
                return float(radius_match.group(1))
            
            # Fallback based on incident severity
            severity = incident.get('severity', '').lower()
            if 'severe' in severity:
                return 3.0
            elif 'high' in severity:
                return 2.0
            else:
                return 1.5
        except:
            return 2.0
    
    def _extract_areas(self, response_text: str) -> List[str]:
        """Extract affected areas from response text"""
        mumbai_areas = ['andheri', 'bandra', 'worli', 'thane', 'mumbai central', 'dadar', 'kurla', 'ghatkopar']
        found_areas = []
        
        for area in mumbai_areas:
            if area in response_text.lower():
                found_areas.append(area.title())
        
        return found_areas[:3]  # Limit to 3 areas
    
    def predict_future_incidents(self, historical_patterns: List[Dict], 
                               current_conditions: Dict) -> List[Dict]:
        """Predict potential future incidents based on patterns"""
        
        prompt = f"""
        Predict potential traffic incidents in Mumbai for the next 4 hours based on:
        
        Historical Incident Patterns:
        {json.dumps(historical_patterns, indent=2)}
        
        Current Conditions:
        - Time: {datetime.now().strftime('%H:%M on %A')}
        - Weather: {current_conditions.get('weather', 'Unknown')}
        - Current Traffic Density: {current_conditions.get('traffic_density', 'Medium')}
        - Active Incidents: {current_conditions.get('active_incidents', 0)}
        
        Based on Mumbai traffic patterns, predict:
        1. High-risk locations for next 4 hours
        2. Most likely incident types
        3. Probability scores
        4. Preventive measures
        
        JSON Response:
        {{
            "predictions": [
                {{
                    "location": "area_name or coordinates",
                    "predicted_time_range": "HH:MM - HH:MM", 
                    "incident_type": "congestion/accident/breakdown/roadwork",
                    "probability": 0.75,
                    "reasoning": "why this prediction",
                    "preventive_measures": ["measure1", "measure2"]
                }}
            ],
            "high_risk_areas": ["area1", "area2"],
            "overall_risk_level": "low/medium/high",
            "recommendations": ["rec1", "rec2"]
        }}
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are a Mumbai traffic prediction expert specializing in incident forecasting and risk assessment."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.4,
                max_tokens=1200
            )
            
            result = json.loads(response.choices[0].message.content)
            result['prediction_timestamp'] = datetime.now().isoformat()
            
            # Filter high-probability predictions
            high_probability_predictions = [
                p for p in result.get('predictions', []) 
                if p.get('probability', 0) > 0.6
            ]
            
            logger.info(f"Generated {len(high_probability_predictions)} high-probability incident predictions")
            return high_probability_predictions
            
        except Exception as e:
            logger.error(f"Incident prediction failed: {e}")
            return []
    
    def generate_incident_report(self, incident: Dict, resolution_data: Dict) -> str:
        """Generate comprehensive incident report"""
        
        prompt = f"""
        Generate a professional incident report for fleet management:
        
        Incident Details:
        {json.dumps(incident, indent=2)}
        
        Resolution Data:
        {json.dumps(resolution_data, indent=2)}
        
        Create a structured report including:
        1. Executive Summary
        2. Incident Timeline  
        3. Impact Analysis
        4. Response Actions Taken
        5. Lessons Learned
        6. Recommendations for Future Prevention
        
        Format as a professional business report.
        """
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are a professional incident reporting analyst for fleet operations."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=2000
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"Incident report generation failed: {e}")
            return f"Error generating incident report: {str(e)}"