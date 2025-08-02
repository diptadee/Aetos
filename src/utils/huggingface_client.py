"""
Hugging Face API Client for Aetos Fleet Management
"""

import requests
import json
import logging
from typing import Dict, List, Optional
from datetime import datetime
import time

logger = logging.getLogger(__name__)


class HuggingFaceClient:
    """
    Client for Hugging Face Inference API
    
    Provides natural language processing capabilities for fleet management
    """
    
    def __init__(self, api_key: str, model_name: str = "microsoft/DialoGPT-medium"):
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = "https://api-inference.huggingface.co/models"
        self.session = requests.Session()
        
        # Set default headers
        self.session.headers.update({
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        })
    
    def generate_text(self, prompt: str, max_length: int = 500, temperature: float = 0.7) -> str:
        """Generate text response using Hugging Face model"""
        
        try:
            url = f"{self.base_url}/{self.model_name}"
            
            # For text generation models
            payload = {
                "inputs": prompt,
                "parameters": {
                    "max_length": max_length,
                    "temperature": temperature,
                    "return_full_text": False,
                    "do_sample": True
                }
            }
            
            response = self.session.post(url, json=payload)
            
            if response.status_code == 200:
                result = response.json()
                
                if isinstance(result, list) and len(result) > 0:
                    if 'generated_text' in result[0]:
                        generated_text = result[0]['generated_text']
                        # Clean up the response
                        if generated_text.startswith(prompt):
                            generated_text = generated_text[len(prompt):].strip()
                        return generated_text
                    else:
                        return str(result[0])
                else:
                    return "No response generated"
            else:
                logger.error(f"Hugging Face API error: {response.status_code} - {response.text}")
                return f"Error: {response.status_code}"
                
        except Exception as e:
            logger.error(f"Text generation failed: {e}")
            return f"Error: {str(e)}"
    
    def chat_completion(self, messages: List[Dict[str, str]], max_tokens: int = 500) -> str:
        """
        Simulate OpenAI-style chat completion using text generation
        """
        
        try:
            # Convert messages to a single prompt
            prompt = self._messages_to_prompt(messages)
            
            # Use a conversational model if available
            conversational_models = [
                "microsoft/DialoGPT-medium",
                "microsoft/DialoGPT-large", 
                "facebook/blenderbot-400M-distill",
                "google/flan-t5-base"
            ]
            
            # Try to use a conversational model
            current_model = self.model_name
            if current_model not in conversational_models:
                current_model = "microsoft/DialoGPT-medium"
            
            url = f"{self.base_url}/{current_model}"
            
            # For conversational models
            payload = {
                "inputs": prompt,
                "parameters": {
                    "max_length": max_tokens,
                    "temperature": 0.7,
                    "do_sample": True,
                    "pad_token_id": 50256
                }
            }
            
            response = self.session.post(url, json=payload)
            
            if response.status_code == 200:
                result = response.json()
                
                if isinstance(result, list) and len(result) > 0:
                    if 'generated_text' in result[0]:
                        generated = result[0]['generated_text']
                        # Extract just the new response
                        if generated.startswith(prompt):
                            generated = generated[len(prompt):].strip()
                        return generated
                    else:
                        return str(result[0])
                else:
                    return "No response generated"
            else:
                logger.warning(f"Conversational model failed, falling back to text generation")
                return self.generate_text(prompt, max_tokens)
                
        except Exception as e:
            logger.error(f"Chat completion failed: {e}")
            return f"I apologize, but I'm having trouble processing your request: {str(e)}"
    
    def _messages_to_prompt(self, messages: List[Dict[str, str]]) -> str:
        """Convert OpenAI-style messages to a single prompt"""
        
        prompt_parts = []
        
        for message in messages:
            role = message.get('role', 'user')
            content = message.get('content', '')
            
            if role == 'system':
                prompt_parts.append(f"System: {content}")
            elif role == 'user':
                prompt_parts.append(f"Human: {content}")
            elif role == 'assistant':
                prompt_parts.append(f"Assistant: {content}")
        
        prompt_parts.append("Assistant:")
        return "\n".join(prompt_parts)
    
    def analyze_text(self, text: str, task: str = "sentiment-analysis") -> Dict:
        """Analyze text using Hugging Face inference API"""
        
        try:
            # Map tasks to model endpoints
            task_models = {
                "sentiment-analysis": "cardiffnlp/twitter-roberta-base-sentiment-latest",
                "text-classification": "facebook/bart-large-mnli",
                "summarization": "facebook/bart-large-cnn",
                "question-answering": "deepset/roberta-base-squad2"
            }
            
            model = task_models.get(task, "cardiffnlp/twitter-roberta-base-sentiment-latest")
            url = f"{self.base_url}/{model}"
            
            if task == "sentiment-analysis":
                payload = {"inputs": text}
            elif task == "summarization":
                payload = {
                    "inputs": text,
                    "parameters": {"max_length": 150, "min_length": 30}
                }
            else:
                payload = {"inputs": text}
            
            response = self.session.post(url, json=payload)
            
            if response.status_code == 200:
                result = response.json()
                return {"status": "success", "result": result}
            else:
                logger.error(f"Text analysis failed: {response.status_code}")
                return {"status": "error", "error": response.text}
                
        except Exception as e:
            logger.error(f"Text analysis failed: {e}")
            return {"status": "error", "error": str(e)}
    
    def process_fleet_command(self, command: str, fleet_context: Dict) -> Dict:
        """Process natural language fleet management command"""
        
        prompt = f"""
        You are an AI assistant for fleet management in Mumbai. Analyze this command and provide a structured response.
        
        Fleet Context:
        - Total Vehicles: {fleet_context.get('summary', {}).get('total_vehicles', 0)}
        - Active Vehicles: {fleet_context.get('summary', {}).get('active_vehicles', 0)}
        - Idle Vehicles: {fleet_context.get('summary', {}).get('idle_vehicles', 0)}
        
        Command: "{command}"
        
        Respond with a helpful analysis and suggested actions for this fleet management command.
        """
        
        try:
            response = self.chat_completion([
                {"role": "system", "content": "You are a helpful fleet management assistant."},
                {"role": "user", "content": prompt}
            ])
            
            return {
                "command_understood": True,
                "response": response,
                "confidence": 0.8,
                "processed_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Fleet command processing failed: {e}")
            return {
                "command_understood": False,
                "response": "I'm sorry, I couldn't process that command.",
                "error": str(e),
                "confidence": 0.0
            }
    
    def generate_status_report(self, fleet_data: Dict) -> str:
        """Generate a natural language fleet status report"""
        
        prompt = f"""
        Generate a concise fleet status report based on this data:
        
        Fleet Summary:
        - Total Vehicles: {fleet_data.get('summary', {}).get('total_vehicles', 0)}
        - Active: {fleet_data.get('summary', {}).get('active_vehicles', 0)}
        - Idle: {fleet_data.get('summary', {}).get('idle_vehicles', 0)}
        - Incidents: {len(fleet_data.get('incidents', []))}
        
        Write a professional 2-3 sentence summary for a logistics manager.
        """
        
        try:
            response = self.chat_completion([
                {"role": "system", "content": "You are a professional fleet operations analyst."},
                {"role": "user", "content": prompt}
            ])
            
            return response if response else "Fleet status report unavailable."
            
        except Exception as e:
            logger.error(f"Status report generation failed: {e}")
            return f"Unable to generate status report: {str(e)}"
    
    def suggest_optimizations(self, performance_data: Dict) -> List[str]:
        """Generate optimization suggestions using AI"""
        
        prompt = f"""
        Analyze this fleet performance data and suggest 3-5 specific optimizations:
        
        Performance Data:
        {json.dumps(performance_data, indent=2)}
        
        Provide actionable recommendations for:
        - Route efficiency
        - Cost reduction
        - Service improvements
        
        List each suggestion on a new line starting with a dash.
        """
        
        try:
            response = self.chat_completion([
                {"role": "system", "content": "You are a logistics optimization expert."},
                {"role": "user", "content": prompt}
            ])
            
            if response:
                # Extract suggestions from response
                suggestions = []
                for line in response.split('\n'):
                    line = line.strip()
                    if line.startswith('-') or line.startswith('•'):
                        suggestions.append(line[1:].strip())
                    elif line and not line.startswith('#'):
                        suggestions.append(line)
                
                return suggestions[:5]  # Limit to 5 suggestions
            else:
                return ["Unable to generate optimization suggestions at this time."]
                
        except Exception as e:
            logger.error(f"Optimization suggestions failed: {e}")
            return [f"Error generating suggestions: {str(e)}"]
    
    def health_check(self) -> bool:
        """Check if Hugging Face API is accessible"""
        
        try:
            # Simple test with a small model
            url = f"{self.base_url}/cardiffnlp/twitter-roberta-base-sentiment-latest"
            payload = {"inputs": "Hello world"}
            
            response = self.session.post(url, json=payload, timeout=10)
            return response.status_code == 200
            
        except Exception as e:
            logger.error(f"Hugging Face health check failed: {e}")
            return False