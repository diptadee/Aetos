"""
LLM-powered Natural Language Command Processor for Fleet Management
"""

from typing import Dict, List, Optional
import json
import re
import logging
from datetime import datetime
import sys
import os

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))
from src.utils.huggingface_client import HuggingFaceClient

logger = logging.getLogger(__name__)


class LLMCommandProcessor:
    """
    Processes natural language commands for fleet management
    Examples:
    - "Send all idle vehicles to Andheri area"
    - "Reroute vehicles near Bandra due to heavy traffic"
    - "Show me vehicles delayed more than 30 minutes"
    """
    
    def __init__(self, huggingface_api_key: str, model_name: str = "microsoft/DialoGPT-medium"):
        self.client = HuggingFaceClient(huggingface_api_key, model_name)
    
    def process_command(self, natural_language_input: str, fleet_context: Dict) -> Dict:
        """Convert natural language to structured fleet commands"""
        
        prompt = f"""
        You are Aetos Fleet Management AI. Convert natural language commands to structured JSON actions.
        
        Available Fleet Context:
        {json.dumps(fleet_context, indent=2)}
        
        Available Commands:
        1. VEHICLE_FILTER - Filter vehicles by criteria
        2. VEHICLE_ASSIGN_ROUTE - Assign routes to vehicles  
        3. VEHICLE_REROUTE - Reroute specific vehicles
        4. FLEET_OPTIMIZE - Optimize fleet positioning
        5. INCIDENT_REPORT - Report or query incidents
        6. ANALYTICS_QUERY - Get fleet analytics
        
        User Input: "{natural_language_input}"
        
        Convert to JSON command structure:
        {{
            "command_type": "COMMAND_NAME",
            "parameters": {{
                "vehicle_filter": {{"status": "idle", "location_near": "area_name"}},
                "action": "specific_action",
                "target_location": [lat, lon] or "area_name",
                "conditions": ["condition1", "condition2"],
                "priority": "high/medium/low"
            }},
            "explanation": "Human readable explanation of what will happen",
            "confidence": 0.95,
            "requires_confirmation": true/false
        }}
        
        Mumbai Area Recognition:
        - Andheri, Bandra, Worli, Thane, Mumbai Central, etc.
        - Convert area names to approximate coordinates
        """
        
        try:
            # Use Hugging Face for command processing
            response = self.client.process_fleet_command(natural_language_input, fleet_context)
            
            # Try to extract structured data from response
            if response.get('command_understood'):
                # Parse the response to extract command structure
                result = self._parse_command_response(response['response'], natural_language_input, fleet_context)
                result['processed_at'] = datetime.now().isoformat()
                result['original_input'] = natural_language_input
                result['confidence'] = response.get('confidence', 0.8)
                
                logger.info(f"Processed command: {result.get('command_type')} (confidence: {result.get('confidence')})")
                return result
            else:
                return {
                    "command_type": "ERROR",
                    "error": response.get('error', 'Unknown error'),
                    "explanation": response.get('response', 'Sorry, I couldn\'t understand that command.'),
                    "confidence": 0.0
                }
            
        except Exception as e:
            logger.error(f"Command processing failed: {e}")
            return {
                "command_type": "ERROR",
                "error": str(e),
                "explanation": "Sorry, I couldn't understand that command. Please try rephrasing.",
                "confidence": 0.0
            }
    
    def _parse_command_response(self, response_text: str, original_input: str, fleet_context: Dict) -> Dict:
        """Parse the AI response to extract command structure"""
        
        # Simple rule-based parsing to extract command intent
        lower_input = original_input.lower()
        
        if any(word in lower_input for word in ['send', 'dispatch', 'assign']):
            return {
                "command_type": "VEHICLE_ASSIGN_ROUTE",
                "parameters": {
                    "action": "assign_route",
                    "priority": "medium"
                },
                "explanation": response_text,
                "requires_confirmation": True
            }
        elif any(word in lower_input for word in ['reroute', 'redirect', 'change route']):
            return {
                "command_type": "VEHICLE_REROUTE",
                "parameters": {
                    "action": "reroute",
                    "priority": "high"
                },
                "explanation": response_text,
                "requires_confirmation": True
            }
        elif any(word in lower_input for word in ['show', 'display', 'list', 'find']):
            return {
                "command_type": "VEHICLE_FILTER",
                "parameters": {
                    "action": "filter_vehicles",
                    "priority": "low"
                },
                "explanation": response_text,
                "requires_confirmation": False
            }
        elif any(word in lower_input for word in ['optimize', 'improve']):
            return {
                "command_type": "FLEET_OPTIMIZE",
                "parameters": {
                    "action": "optimize_fleet",
                    "priority": "medium"
                },
                "explanation": response_text,
                "requires_confirmation": True
            }
        else:
            return {
                "command_type": "ANALYTICS_QUERY",
                "parameters": {
                    "action": "query",
                    "priority": "low"
                },
                "explanation": response_text,
                "requires_confirmation": False
            }
    
    def generate_status_report(self, fleet_data: Dict, include_insights: bool = True) -> str:
        """Generate natural language fleet status report"""
        
        prompt = f"""
        Generate a concise, professional fleet status report in natural language.
        
        Fleet Data:
        {json.dumps(fleet_data, indent=2)}
        
        Include:
        - Current fleet overview
        - Key performance metrics
        - Any issues or alerts
        - {"Business insights and recommendations" if include_insights else ""}
        
        Write as if reporting to a logistics manager. Be concise but informative.
        """
        
        try:
            return self.client.generate_status_report(fleet_data)
            
        except Exception as e:
            logger.error(f"Status report generation failed: {e}")
            return f"Error generating status report: {str(e)}"
    
    def suggest_optimizations(self, performance_data: Dict) -> List[str]:
        """Generate optimization suggestions based on performance data"""
        
        prompt = f"""
        Analyze fleet performance data and suggest specific optimizations:
        
        Performance Data:
        {json.dumps(performance_data, indent=2)}
        
        Provide 3-5 specific, actionable optimization suggestions.
        Focus on:
        - Route efficiency improvements
        - Cost reduction opportunities  
        - Service quality enhancements
        - Risk mitigation
        
        Return as a simple list of recommendations.
        """
        
        try:
            return self.client.suggest_optimizations(performance_data)
            
        except Exception as e:
            logger.error(f"Optimization suggestions failed: {e}")
            return [f"Error generating suggestions: {str(e)}"]