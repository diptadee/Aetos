#!/usr/bin/env python3
"""
Quick API Key Setup - Manual Entry
"""

def quick_setup():
    print("Quick API Key Setup for Aetos")
    print("=" * 30)
    
    # Get keys
    print("\nEnter your API keys:")
    mappls_key = input("Mappls API Key (or 'demo'): ").strip()
    hf_key = input("Hugging Face API Key: ").strip()
    
    # Read current .env
    with open('.env', 'r') as f:
        content = f.read()
    
    # Replace keys
    if mappls_key.lower() == 'demo':
        content = content.replace("your_mappls_api_key_here", "demo_key")
        content = content.replace("your_mappls_client_id_here", "demo_client_id")
        content = content.replace("your_mappls_client_secret_here", "demo_client_secret")
        content = content.replace("DEMO_MODE=false", "DEMO_MODE=true")
        print("Demo mode enabled for Mappls")
    else:
        content = content.replace("your_mappls_api_key_here", mappls_key)
    
    if hf_key:
        content = content.replace("your_huggingface_api_key_here", hf_key)
        print("Hugging Face API key configured")
    
    # Write back
    with open('.env', 'w') as f:
        f.write(content)
    
    print("\nConfiguration complete!")
    print("Next steps:")
    print("1. Start Redis: docker run -d -p 6379:6379 redis:alpine")
    print("2. Test system: python test_complete_system.py")
    print("3. Run dashboard: streamlit run dashboard/app.py")

if __name__ == "__main__":
    quick_setup()