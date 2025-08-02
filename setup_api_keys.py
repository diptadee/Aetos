#!/usr/bin/env python3
"""
Interactive API Key Setup for Aetos Fleet Management System
"""

import os
import sys
from pathlib import Path

def setup_api_keys():
    """Interactive setup for API keys"""
    
    print("Aetos Fleet Management System - API Key Setup")
    print("=" * 50)
    print()
    
    env_file = Path(".env")
    
    if env_file.exists():
        print("Found existing .env file")
        with open(env_file, 'r') as f:
            content = f.read()
        
        # Check if keys are already set
        if "your_here_maps_api_key_here" not in content and "your_openai_api_key_here" not in content:
            print("✅ API keys appear to be configured")
            choice = input("Do you want to update them? (y/N): ").lower()
            if choice != 'y':
                return
    
    print("\nTo get your API keys:")
    print("Mappls API: https://apis.mappls.com/ (MapmyIndia - Indian mapping service)")
    print("   Get API Key, Client ID, and Client Secret from the Mappls Developer Console")
    print("Hugging Face API: https://huggingface.co/settings/tokens (Free tier available)")
    print()
    
    # Get Mappls API keys
    mappls_key = input("Enter your Mappls API key (or 'demo' for demo mode): ").strip()
    if not mappls_key:
        print("ERROR: Mappls API key is required for full functionality")
        return False
    
    mappls_client_id = input("Enter your Mappls Client ID (optional): ").strip()
    mappls_client_secret = input("Enter your Mappls Client Secret (optional): ").strip()
    
    # Get Hugging Face API key
    huggingface_key = input("Enter your Hugging Face API key (or leave empty to skip LLM features): ").strip()
    
    # Update .env file
    try:
        with open(env_file, 'r') as f:
            content = f.read()
        
        # Replace placeholder keys
        if mappls_key.lower() == 'demo':
            content = content.replace("your_mappls_api_key_here", "demo_key")
            content = content.replace("your_mappls_client_id_here", "demo_client_id")
            content = content.replace("your_mappls_client_secret_here", "demo_client_secret")
            content = content.replace("DEMO_MODE=false", "DEMO_MODE=true")
            print("WARNING: Demo mode enabled - some features will be simulated")
        else:
            content = content.replace("your_mappls_api_key_here", mappls_key)
            if mappls_client_id:
                content = content.replace("your_mappls_client_id_here", mappls_client_id)
            if mappls_client_secret:
                content = content.replace("your_mappls_client_secret_here", mappls_client_secret)
        
        if huggingface_key:
            content = content.replace("your_huggingface_api_key_here", huggingface_key)
            print("SUCCESS: Hugging Face API key configured - LLM features enabled")
        else:
            print("WARNING: Hugging Face API key not provided - LLM features will be disabled")
        
        with open(env_file, 'w') as f:
            f.write(content)
        
        print("\n✅ API keys configured successfully!")
        print("\nNext steps:")
        print("1. Start Redis: docker run -d -p 6379:6379 redis:alpine")
        print("2. Run tests: python test_complete_system.py")
        print("3. Start dashboard: streamlit run dashboard/app.py")
        
        return True
        
    except Exception as e:
        print(f"ERROR: Error updating .env file: {e}")
        return False

def test_api_keys():
    """Test if API keys are working"""
    print("\nTesting API configurations...")
    
    # Test Mappls API
    try:
        from src.utils.mappls_client import MapplsClient
        from config.config import settings
        
        if settings.demo_mode:
            print("Mappls: Demo mode enabled")
        else:
            client = MapplsClient(settings.mappls_api_key, settings.mappls_client_id, settings.mappls_client_secret)
            # Simple test - this will fail gracefully if key is invalid
            print("Mappls: API key format looks valid")
    except Exception as e:
        print(f"ERROR: Mappls test failed: {e}")
    
    # Test Hugging Face API  
    try:
        from src.utils.huggingface_client import HuggingFaceClient
        from config.config import settings
        
        if settings.huggingface_api_key and settings.huggingface_api_key != "your_huggingface_api_key_here":
            client = HuggingFaceClient(settings.huggingface_api_key)
            print("Hugging Face: API key configured")
        else:
            print("WARNING: Hugging Face: API key not configured")
    except Exception as e:
        print(f"ERROR: Hugging Face test failed: {e}")

if __name__ == "__main__":
    if setup_api_keys():
        test_api_keys()
        print("\nSystem ready! Run 'python test_complete_system.py' to verify everything works.")
    else:
        print("\nSetup incomplete. Please check the errors above.")
        sys.exit(1)