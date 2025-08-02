"""
LLM-powered Chat Interface for Dashboard
"""

import streamlit as st
from typing import Dict, List
import json
from datetime import datetime
import sys
import os

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.agents.llm_command_processor import LLMCommandProcessor
from src.utils.huggingface_client import HuggingFaceClient


class DashboardChatInterface:
    """
    Chat interface for natural language fleet management
    """
    
    def __init__(self, huggingface_api_key: str, model_name: str = "microsoft/DialoGPT-medium"):
        self.command_processor = LLMCommandProcessor(huggingface_api_key, model_name)
        self.huggingface_client = HuggingFaceClient(huggingface_api_key, model_name)
        
        if 'chat_history' not in st.session_state:
            st.session_state.chat_history = []
    
    def render_chat_interface(self, fleet_data: Dict):
        """Render the chat interface in Streamlit"""
        
        st.subheader("🤖 Fleet Management AI Assistant")
        
        # Chat history
        chat_container = st.container()
        with chat_container:
            for message in st.session_state.chat_history[-10:]:  # Show last 10 messages
                with st.chat_message(message["role"]):
                    st.write(message["content"])
                    if message.get("data"):
                        st.json(message["data"])
        
        # Chat input
        if prompt := st.chat_input("Ask me about your fleet or give commands..."):
            # Add user message
            st.session_state.chat_history.append({
                "role": "user",
                "content": prompt,
                "timestamp": datetime.now().isoformat()
            })
            
            # Process command
            with st.spinner("Processing your request..."):
                response = self._process_chat_message(prompt, fleet_data)
            
            # Add assistant response
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": response["message"],
                "data": response.get("data"),
                "timestamp": datetime.now().isoformat()
            })
            
            st.rerun()
    
    def _process_chat_message(self, message: str, fleet_data: Dict) -> Dict:
        """Process chat message and return response"""
        
        try:
            # Check if it's a command or query
            if any(word in message.lower() for word in ['send', 'assign', 'reroute', 'move', 'dispatch']):
                # Process as command
                command_result = self.command_processor.process_command(message, fleet_data)
                
                if command_result.get("command_type") == "ERROR":
                    return {
                        "message": command_result.get("explanation", "Sorry, I couldn't process that command."),
                        "data": command_result
                    }
                
                # Execute command (in real implementation)
                execution_result = self._simulate_command_execution(command_result)
                
                return {
                    "message": f"✅ {command_result.get('explanation')}\n\nResult: {execution_result}",
                    "data": command_result
                }
            
            elif any(word in message.lower() for word in ['status', 'report', 'summary', 'how many', 'what is']):
                # Generate status report
                report = self.command_processor.generate_status_report(fleet_data)
                return {"message": report}
            
            elif any(word in message.lower() for word in ['optimize', 'improve', 'suggest', 'recommend']):
                # Generate optimization suggestions
                suggestions = self.command_processor.suggest_optimizations(fleet_data)
                suggestion_text = "Here are my optimization recommendations:\n\n" + \
                                "\n".join([f"• {s}" for s in suggestions])
                
                return {"message": suggestion_text}
            
            elif any(word in message.lower() for word in ['route', 'path', 'direction', 'best way']):
                # Route advice
                return {
                    "message": "I can help with route optimization! Please specify:\n" + \
                             "- Origin and destination locations\n" + \
                             "- Or ask about a specific vehicle's route\n" + \
                             "- Or request route analysis for current conditions"
                }
            
            else:
                # General fleet management query
                return self._handle_general_query(message, fleet_data)
                
        except Exception as e:
            return {
                "message": f"Sorry, I encountered an error: {str(e)}",
                "data": {"error": str(e)}
            }
    
    def _simulate_command_execution(self, command: Dict) -> str:
        """Simulate command execution (replace with real implementation)"""
        
        command_type = command.get("command_type")
        
        if command_type == "VEHICLE_FILTER":
            return f"Found 3 vehicles matching criteria. Ready for next action."
        
        elif command_type == "VEHICLE_ASSIGN_ROUTE":
            return f"Route assigned to selected vehicles. ETA: 45 minutes."
        
        elif command_type == "VEHICLE_REROUTE":
            return f"Rerouting completed. New route saves 12 minutes."
        
        elif command_type == "FLEET_OPTIMIZE":
            return f"Fleet positioning optimized. Efficiency improved by 8%."
        
        else:
            return "Command queued for execution."
    
    def _handle_general_query(self, message: str, fleet_data: Dict) -> Dict:
        """Handle general fleet management queries"""
        
        # Use OpenAI to generate contextual response
        try:
            prompt = f"""
            User Question: "{message}"
            
            Fleet Context:
            - Total Vehicles: {fleet_data.get('summary', {}).get('total_vehicles', 0)}
            - Active: {fleet_data.get('summary', {}).get('active_vehicles', 0)}
            - Idle: {fleet_data.get('summary', {}).get('idle_vehicles', 0)}
            - Incidents: {len(fleet_data.get('incidents', []))}
            
            Provide a helpful, professional response about fleet management.
            Be specific and actionable when possible.
            """
            
            response = self.huggingface_client.chat_completion([
                {"role": "system", "content": "You are a helpful fleet management assistant for Mumbai logistics operations."},
                {"role": "user", "content": prompt}
            ])
            
            return {"message": response}
            
        except Exception as e:
            return {
                "message": "I'm here to help with fleet management questions. You can ask about:\n" + \
                         "• Vehicle status and locations\n" + \
                         "• Route optimization\n" + \
                         "• Traffic incidents\n" + \
                         "• Fleet performance\n" + \
                         "• Operational recommendations"
            }
    
    def render_quick_actions(self):
        """Render quick action buttons"""
        
        st.subheader("🚀 Quick Actions")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("📊 Fleet Status"):
                st.session_state.chat_history.append({
                    "role": "user",
                    "content": "Give me a fleet status report",
                    "timestamp": datetime.now().isoformat()
                })
                st.rerun()
        
        with col2:
            if st.button("🔄 Optimize Routes"):
                st.session_state.chat_history.append({
                    "role": "user", 
                    "content": "Suggest route optimizations for current traffic",
                    "timestamp": datetime.now().isoformat()
                })
                st.rerun()
        
        with col3:
            if st.button("⚠️ Check Incidents"):
                st.session_state.chat_history.append({
                    "role": "user",
                    "content": "What traffic incidents are affecting my fleet?",
                    "timestamp": datetime.now().isoformat()
                })
                st.rerun()
        
        # Sample commands
        with st.expander("💡 Sample Commands"):
            st.write("""
            **Vehicle Management:**
            - "Send all idle vehicles to Andheri area"
            - "Reroute vehicles near Bandra due to traffic jam"
            - "Show me vehicles delayed more than 30 minutes"
            
            **Route Optimization:**
            - "Optimize routes for evening rush hour"
            - "Find fastest route from Mumbai Central to Thane"
            - "Avoid Western Express Highway for next 2 hours"
            
            **Fleet Analytics:**
            - "How is my fleet performing today?"
            - "Which areas have the most delays?"
            - "Give me cost optimization suggestions"
            """)


# Integration with main dashboard
def add_chat_to_dashboard(dashboard_instance, fleet_data: Dict):
    """Add chat interface to existing dashboard"""
    
    # Check if Hugging Face API key is available
    huggingface_api_key = st.secrets.get("HUGGINGFACE_API_KEY") or os.getenv("HUGGINGFACE_API_KEY")
    
    if not huggingface_api_key:
        st.info("🤖 Enable AI Assistant by adding HUGGINGFACE_API_KEY to your Streamlit secrets")
        return
    
    try:
        chat_interface = DashboardChatInterface(huggingface_api_key)
        
        # Add to sidebar or main area
        with st.sidebar:
            with st.expander("🤖 AI Assistant", expanded=False):
                chat_interface.render_quick_actions()
        
        # Main chat interface (optional)
        if st.checkbox("Show AI Chat Interface"):
            chat_interface.render_chat_interface(fleet_data)
            
    except Exception as e:
        st.error(f"AI Assistant error: {e}")
        st.info("AI features require valid Hugging Face API key")