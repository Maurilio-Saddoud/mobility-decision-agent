import json
import httpx
import asyncio
import os

async def test_basic_conversation():
    """Test the basic conversation functionality without auth"""
    
    # Test payload as form data
    form_data = {
        "input": "Hi, I need help with a workforce mobility decision. We have a tech project that needs a senior developer for 6 months.",
        "model": "o4-mini"
    }
    
    print("🧪 Testing basic mobility conversation...")
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                "http://localhost:8000/orchestrator_agent/stream",
                data=form_data,  # Use form data instead of JSON
                timeout=30.0
            )
            
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                print("✅ Agent responding...")
                full_response = ""
                async for line in response.aiter_lines():
                    if line.startswith("data:"):
                        try:
                            data_content = line[5:]  # Remove 'data:' prefix
                            data = json.loads(data_content)
                            
                            if data.get('type') == 'text':
                                content = data.get('content', '')
                                full_response += content
                                print(content, end='', flush=True)
                            elif data.get('type') == 'done':
                                print(f"\n\n✅ Conversation complete!")
                                print(f"📝 Full response: {full_response}")
                                break
                            elif data.get('type') == 'error':
                                print(f"\n❌ Error from agent: {data.get('content')}")
                                break
                        except json.JSONDecodeError as e:
                            continue
            else:
                print(f"❌ Error: {response.status_code} - {response.text}")
                
        except httpx.ConnectError as e:
            print(f"❌ Connection error: {e}")
            print("Server is not running or not accessible!")
            print("Please start the server with: uvicorn app.main:app --reload --port 8000")
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            print("Check server logs for import or startup errors")

async def test_orchestrator_with_files():
    """Test the orchestrator with file uploads to see multi-file processing"""
    
    print("\n🧪 Testing orchestrator with CSV files...")
    
    # Get CSV files from the mobility_cost_estimates directory
    csv_files = []
    csv_dir = "mobility_cost_estimates"
    
    if os.path.exists(csv_dir):
        for filename in os.listdir(csv_dir):
            if filename.endswith('.csv'):
                csv_files.append(os.path.join(csv_dir, filename))
    
    if not csv_files:
        print("❌ No CSV files found in mobility_cost_estimates directory")
        return
    
    print(f"📁 Found {len(csv_files)} CSV files: {[os.path.basename(f) for f in csv_files]}")
    
    async with httpx.AsyncClient() as client:
        try:
            # Prepare form data and files
            form_data = {
                "input": "Please analyze these workforce mobility cost files and provide recommendations",
                "model": "o4-mini"
            }
            
            # Prepare files for upload
            files_to_upload = []
            for csv_file in csv_files:
                with open(csv_file, 'rb') as f:
                    files_to_upload.append(('files', (os.path.basename(csv_file), f.read(), 'text/csv')))
            
            print(f"🚀 Uploading {len(files_to_upload)} files...")
            
            response = await client.post(
                "http://localhost:8000/orchestrator_agent/stream",
                data=form_data,
                files=files_to_upload,
                timeout=60.0  # Longer timeout for file processing
            )
            
            print(f"Status: {response.status_code}")
            
            if response.status_code == 200:
                print("✅ Agent analyzing files...")
                full_response = ""
                async for line in response.aiter_lines():
                    if line.startswith("data:"):
                        try:
                            data_content = line[5:]  # Remove 'data:' prefix
                            data = json.loads(data_content)
                            
                            if data.get('type') == 'text':
                                content = data.get('content', '')
                                full_response += content
                                print(content, end='', flush=True)
                            elif data.get('type') == 'done':
                                print(f"\n\n✅ Analysis complete!")
                                print(f"📝 Total response length: {len(full_response)} characters")
                                break
                            elif data.get('type') == 'error':
                                print(f"\n❌ Error from agent: {data.get('content')}")
                                break
                        except json.JSONDecodeError as e:
                            continue
            else:
                print(f"❌ Error: {response.status_code} - {response.text}")
                
        except httpx.ConnectError as e:
            print(f"❌ Connection error: {e}")
            print("Server is not running or not accessible!")
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_basic_conversation())
    asyncio.run(test_orchestrator_with_files()) 