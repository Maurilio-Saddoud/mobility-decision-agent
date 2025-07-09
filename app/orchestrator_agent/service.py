"""Mobility Decision Agent - Simplified orchestrator using 2025 Responses API."""
import json
import logging
import csv
import io
from typing import Any, Dict, List, AsyncIterator, Optional

from fastapi import UploadFile
from openai import AsyncOpenAI

from app.config import get_settings
from app.orchestrator_agent.prompts.mobility_system_prompt import get_mobility_system_prompt

logger = logging.getLogger(__name__)

settings = get_settings()
openai_client = AsyncOpenAI(api_key=settings.openai_api_key)

# ---------------------------------------------------------------------
# Cost Projection Analysis Function (using o3 + Code Interpreter via Responses API)
# ---------------------------------------------------------------------
async def analyze_cost_projections(query: str, structured_files: List[Dict[str, Any]]) -> AsyncIterator[str]:
    """Analyze cost projections using o3 + Code Interpreter via Responses API with streaming."""
    logger.info(f"📊 Starting cost projection analysis with query: '{query}' and {len(structured_files)} files")
    
    try:
        # Format structured data into the prompt
        data_context = f"\n\n## COMPREHENSIVE DATA ANALYSIS REQUIRED\n"
        data_context += f"You have {len(structured_files)} files to analyze together. ALL files relate to the same candidates:\n\n"
        
        for file_data in structured_files:
            data_context += f"### {file_data['file_name']}\n"
            data_context += f"Headers: {', '.join(file_data['file_headers'])}\n"
            data_context += f"Complete data ({len(file_data['file_contents'])} rows):\n"
            
            # Include ALL rows since we typically have small datasets
            for row in file_data['file_contents']:
                data_context += f"  {row}\n"
            data_context += "\n"
        
        data_context += f"\n**IMPORTANT**: Analyze ALL {len(structured_files)} files together. Each candidate appears across multiple files. Combine data from all files for comprehensive analysis.\n"
        
        logger.info(f"📋 Data context prepared: {len(data_context)} chars")
        logger.info(f"🔍 Sample data context: {data_context[:300]}...")
        
        # Log summary of all files being sent to o3
        logger.info(f"📊 DATA BEING SENT TO O3:")
        for i, file_data in enumerate(structured_files):
            logger.info(f"  File {i+1}: {file_data['file_name']} - {len(file_data['file_contents'])} rows")
            logger.info(f"    Headers: {file_data['file_headers']}")
            logger.info(f"    Sample data: {file_data['file_contents'][0] if file_data['file_contents'] else 'No data'}")
        
        full_input = f"Please analyze the provided data to answer this question: {query}\n{data_context}"
        logger.info(f"🚀 Calling o3 with input length: {len(full_input)} chars")
        logger.info(f"📋 Full data context length: {len(data_context)} chars")
        
        # Log the actual data context being sent (first 1000 chars to see more files)
        logger.info(f"🔍 Extended data context preview: {data_context[:1000]}...")
        
        # Use the 2025 Responses API with code interpreter and streaming
        response = await openai_client.responses.create(
            model="o3",
            input=full_input,
            tools=[{
                "type": "code_interpreter",
                "container": {"type": "auto"}
            }],
            stream=True,  # Enable streaming
            instructions="""You are a mobility cost analysis expert. When analyzing the provided data:

1. **CRITICAL**: Use ALL files provided - each candidate appears across multiple files (benefits, costs, timeline, strategic summary, taxes)
2. **COMBINE DATA**: For each candidate, merge information from ALL files to get complete picture
3. Calculate comprehensive totals by combining data from all relevant files
4. Create code/calculations to analyze patterns across ALL datasets
5. Provide data-driven insights that synthesize information from all files
6. Focus on cost projections, savings opportunities, and strategic implications

**ANALYSIS REQUIREMENTS**:
- Process every file provided in the data
- For each candidate, combine data from ALL files (benefits + costs + timeline + strategic + taxes)
- Calculate total cost per candidate using ALL relevant cost categories
- Reference data from multiple files in your analysis
- Show that you've used data from every file provided

**CRITICAL OUTPUT FORMATTING - MUST FOLLOW EXACTLY**:
- Start with a clear title using # header
- Use ## for main sections
- Use ### for subsections
- **ALWAYS** separate sections with blank lines
- Use markdown tables with proper alignment
- Use bullet points (- ) for lists
- Use **bold** for emphasis on key numbers
- Keep paragraphs SHORT (max 2-3 sentences)
- Use line breaks between different insights

**REQUIRED STRUCTURE - FOLLOW EXACTLY**:

# 📊 Workforce Mobility Cost Analysis

## 💰 Total Cost Breakdown
| Candidate | Total Cost | Deploy Time | Break-Even | ROI Score |
|-----------|------------|-------------|------------|-----------|
| Alice     | $X,XXX     | XX days     | Month XX   | X.XX      |
| Bob       | $X,XXX     | XX days     | Month XX   | X.XX      |

## ⚡ Key Insights

### Fastest Deployment
- **[Name]**: XX days deployment with $XXX total cost
- Key advantage: [specific benefit]

### Best ROI
- **[Name]**: ROI of X.XX with break-even at month XX
- Cost advantage: [specific savings]

### Highest Risk
- **[Name]**: [specific risk factor]
- Mitigation: [recommendation]

## 🎯 Strategic Recommendations

### 1. **Immediate Action** 
[Single sentence recommendation]

### 2. **Cost Optimization**
[Single sentence recommendation]

### 3. **Risk Management**
[Single sentence recommendation]

---
*Analysis based on ALL uploaded files: benefits, costs, timeline, strategic summary, taxes*

**FORMATTING RULES**:
- Maximum 400 words total
- Each section must be clearly separated
- Use specific numbers from the data
- Reference candidate names in every insight
- End with the file reference line shown above"""
        )
        
        logger.info("✅ o3 response stream created, starting streaming...")
        
        # Stream the response
        chunk_count = 0
        total_content = ""
        async for event in response:
            chunk_count += 1
            event_type = getattr(event, 'type', 'unknown')
            
            if hasattr(event, 'type') and 'text.delta' in event.type:
                logger.debug(f"📈 Analysis chunk #{chunk_count}: '{event.delta[:50]}...'")
                total_content += event.delta
                yield event.delta
            else:
                logger.debug(f"🔍 Analysis event #{chunk_count}: {event_type}")
        
        logger.info(f"✅ Cost projection analysis completed - streamed {chunk_count} chunks, total content: {len(total_content)} chars")
        
    except Exception as e:
        logger.error(f"❌ Cost projection analysis error: {e}", exc_info=True)
        yield f"Analysis error: {str(e)}"

# ---------------------------------------------------------------------
# Main Orchestrator Stream (o4-mini with function calling via Responses API)
# ---------------------------------------------------------------------
async def run_orchestrator_stream(
    query: str,
    files: List[UploadFile],
    previous_response_id: Optional[str] = None,
    max_tokens: int = 4000
) -> AsyncIterator[str]:
    """Main orchestrator using o4-mini with function calling via Responses API."""
    
    logger.info(f"🎯 Starting orchestrator stream with query: '{query}' and {len(files)} files")
    
    # Step 1: Process uploaded files into structured JSON
    structured_files = await convert_files_to_structured_json(files)
    logger.info(f"📁 Processed {len(structured_files)} files:")
    for file_data in structured_files:
        logger.info(f"  - {file_data['file_name']}: {len(file_data['file_contents'])} rows, headers: {file_data['file_headers']}")
    
    # Step 2: Create file context for orchestrator decision making
    file_context = ""
    if structured_files:
        file_context = "\n\n## Available Files:\n"
        for file_data in structured_files:
            file_context += f"- **{file_data['file_name']}**: {', '.join(file_data['file_headers'])}\n"
        file_context += "\nAll files will be analyzed together to provide comprehensive insights.\n"
    
    logger.info(f"📝 File context created: {file_context[:200]}...")
    
    # Step 3: Define available tools
    tools = [{
        "type": "function",
        "name": "analyze_cost_projections",
        "description": "Analyze all uploaded CSV/Excel files using advanced analytics with code interpreter to provide comprehensive cost, benefit, and timeline analysis",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The analysis question or request"}
            },
            "required": ["query"]
        }
    }]
    
    logger.info(f"🔧 Tools configured: {[tool['name'] for tool in tools]}")
    
    # Initialize response_id at function scope
    response_id = None
    
    try:
        full_input = query + file_context
        logger.info(f"🚀 Calling OpenAI orchestrator with input length: {len(full_input)} chars")
        logger.info(f"📋 Full input: {full_input[:500]}...")
        
        # Step 4: Call OpenAI orchestrator with streaming
        api_params = {
            "model": "o4-mini",
            "input": full_input,
            "instructions": get_mobility_system_prompt(),
            "tools": tools,
            "max_output_tokens": max_tokens,
            "stream": True  # Enable streaming
        }
        
        # Add previous response ID for conversation continuity if provided
        if previous_response_id:
            api_params["previous_response_id"] = previous_response_id
            logger.info(f"📋 Using previous response ID for continuity: {previous_response_id}")
        
        response = await openai_client.responses.create(**api_params)
        
        logger.info("✅ OpenAI response stream created, starting event processing...")
        
        # Step 5: Handle streaming events
        pending_function_calls = {}  # Track function calls by item_id
        event_count = 0
        
        async for event in response:
            event_count += 1
            event_type = getattr(event, 'type', 'unknown')
            logger.debug(f"📡 Event #{event_count}: {event_type}")
            
            # Log all event types to see what we're getting
            if event_count <= 10:  # Log first 10 events to see the pattern
                logger.info(f"🔍 Event #{event_count}: {event_type}")
                if hasattr(event, 'response') and hasattr(event.response, 'id'):
                    logger.info(f"    Response ID found: {event.response.id}")
            
            # Capture response ID from response.created event
            if event_type == 'response.created':
                response_id = event.response.id
                logger.info(f"📋 ✅ CAPTURED response ID: {response_id}")
            
            # Also try to capture from other events that might have response ID
            if not response_id and hasattr(event, 'response') and hasattr(event.response, 'id'):
                response_id = event.response.id
                logger.info(f"📋 ✅ CAPTURED response ID from {event_type}: {response_id}")
            
            # Handle text deltas from streaming
            if hasattr(event, 'type') and 'text.delta' in event.type:
                logger.debug(f"💬 Text delta: '{event.delta[:50]}...'")
                yield f"data:{json.dumps({'type': 'text', 'content': event.delta})}\n\n"
            
            # Handle function call item added (contains function name)
            elif hasattr(event, 'type') and event.type == 'response.output_item.added':
                logger.info(f"🆕 Output item added - Event attributes: {dir(event)}")
                
                # Try to access the item/output_item with defensive coding
                item = getattr(event, 'item', None) or getattr(event, 'output_item', None)
                
                if item and hasattr(item, 'type') and item.type == 'function_call':
                    function_name = getattr(item, 'name', None)
                    item_id = getattr(item, 'id', None)
                    
                    if function_name and item_id:
                        pending_function_calls[item_id] = function_name
                        
                        logger.info(f"🔥 FUNCTION CALL DETECTED! Name: {function_name}, ID: {item_id}")
                        logger.info(f"📋 Pending function calls: {pending_function_calls}")
                        
                        if function_name == "analyze_cost_projections":
                            logger.info("✨ analyze_cost_projections function detected - sending analysis message")
                            analysis_msg = "🔍 Running cost projection analysis...\n\n"
                            yield f"data:{json.dumps({'type': 'text', 'content': analysis_msg})}\n\n"
                        else:
                            logger.warning(f"⚠️ Unknown function name: {function_name}")
                    else:
                        logger.warning(f"⚠️ Function call item missing name or id: name={function_name}, id={item_id}")
                else:
                    logger.info(f"🔍 Output item added but not a function call - item type: {getattr(item, 'type', 'unknown') if item else 'None'}")
                    logger.info(f"📋 Available event attributes: {[attr for attr in dir(event) if not attr.startswith('_')]}")
                    
                    # Log the full event structure for debugging
                    if hasattr(event, 'model_dump'):
                        logger.info(f"📊 Full event data: {event.model_dump()}")
                    elif hasattr(event, 'dict'):
                        logger.info(f"📊 Full event data: {event.dict()}")
                    else:
                        logger.info(f"📊 Event type: {type(event)}")
            
            # Handle function call arguments completion
            elif hasattr(event, 'type') and event.type == 'response.function_call_arguments.done':
                function_call_id = event.item_id
                function_name = pending_function_calls.get(function_call_id)
                
                logger.info(f"🎯 FUNCTION ARGUMENTS COMPLETE! ID: {function_call_id}, Name: {function_name}")
                logger.info(f"📄 Arguments: {event.arguments}")
                
                if function_name == "analyze_cost_projections":
                    logger.info("🚀 Executing analyze_cost_projections function...")
                    try:
                        args = json.loads(event.arguments)
                        analysis_query = args.get("query", query)
                        
                        logger.info(f"📊 Analysis query: '{analysis_query}'")
                        logger.info(f"📁 Analyzing {len(structured_files)} files")
                        
                        # Execute the cost analysis and collect the result
                        analysis_result = ""
                        chunk_count = 0
                        async for analysis_chunk in analyze_cost_projections(analysis_query, structured_files):
                            chunk_count += 1
                            analysis_result += analysis_chunk
                            logger.debug(f"📈 Analysis chunk #{chunk_count}: {analysis_chunk[:50]}...")
                            yield f"data:{json.dumps({'type': 'text', 'content': analysis_chunk})}\n\n"
                        
                        logger.info(f"✅ Analysis completed - streamed {chunk_count} chunks")
                        logger.info(f"📋 Total analysis result length: {len(analysis_result)} chars")
                        
                        # Now we need to send the function output back to OpenAI to complete the conversation
                        # This is a critical step for the Responses API function calling flow
                        logger.info("🔄 Sending function output back to OpenAI to complete conversation flow...")
                        
                        # Create a new request with the function output
                        function_output_input = [{
                            "type": "function_call_output",
                            "call_id": function_call_id,
                            "output": analysis_result[:2000]  # Limit output size to avoid API limits
                        }]
                        
                        completion_response = await openai_client.responses.create(
                            model="o4-mini",
                            previous_response_id=response_id,
                            input=function_output_input,
                            tools=tools,
                            stream=True
                        )
                        
                        # Stream any additional response from OpenAI after function completion
                        completion_response_id = None
                        async for completion_event in completion_response:
                            # Capture the new response ID for conversation continuity
                            if hasattr(completion_event, 'type') and completion_event.type == 'response.created':
                                completion_response_id = completion_event.response.id
                                logger.info(f"📋 Captured completion response ID: {completion_response_id}")
                            elif hasattr(completion_event, 'type') and 'text.delta' in completion_event.type:
                                yield f"data:{json.dumps({'type': 'text', 'content': completion_event.delta})}\n\n"
                        
                        # Update the response_id to the completion response for future conversation continuity
                        if completion_response_id:
                            response_id = completion_response_id
                            logger.info(f"📋 Updated response_id to: {response_id}")
                        
                        logger.info("✅ Function output successfully sent to OpenAI")
                        
                    except Exception as e:
                        logger.error(f"❌ Function call error: {e}", exc_info=True)
                        yield f"data:{json.dumps({'type': 'error', 'content': f'Function execution error: {str(e)}'})}\n\n"
                else:
                    logger.warning(f"⚠️ Function call completed but no handler for: {function_name}")
            
            else:
                logger.debug(f"🔍 Unhandled event type: {event_type}")
        
        logger.info(f"🏁 Stream processing complete - processed {event_count} events")
        
        # Emit the response ID for conversation continuity
        if response_id:
            logger.info(f"📋 ✅ EMITTING response ID to frontend: {response_id}")
        else:
            logger.warning("⚠️ No response ID captured from any event - this may indicate an issue")
            logger.info("📋 Available event types seen: check logs above for event details")
        
        # Always send completion message, even if no response_id
        completion_data = {
            'type': 'done', 
            'data': {
                'content': 'Analysis complete',
                'response_id': response_id,
                'events_processed': event_count
            }
        }
        completion_message = f"data:{json.dumps(completion_data)}\n\n"
        logger.info(f"📤 SENDING completion message: {completion_message[:100]}...")
        yield completion_message
        
    except Exception as e:
        logger.error(f"❌ Orchestrator stream error: {e}", exc_info=True)
        yield f"data:{json.dumps({'type': 'error', 'content': str(e)})}\n\n"
        
        # Even on error, try to send completion message with any captured response_id
        error_completion_data = {
            'type': 'done', 
            'data': {
                'content': 'Analysis completed with error',
                'response_id': response_id,
                'error': str(e)
            }
        }
        error_completion_message = f"data:{json.dumps(error_completion_data)}\n\n"
        logger.info(f"📤 SENDING error completion message: {error_completion_message[:100]}...")
        yield error_completion_message

# ---------------------------------------------------------------------
# File utilities
# ---------------------------------------------------------------------
async def convert_files_to_structured_json(files: List[UploadFile]) -> List[Dict[str, Any]]:
    """Convert uploaded files to structured JSON format."""
    
    def _process_csv(content: bytes) -> tuple[List[str], List[Dict[str, Any]]]:
        """Process CSV content into headers and structured data."""
        text_content = content.decode('utf-8')
        csv_reader = csv.reader(io.StringIO(text_content))
        headers = [str(h).strip() for h in next(csv_reader, []) if h.strip()]
        
        rows = []
        for row in csv_reader:
            if len(row) >= len(headers):
                row_dict = {headers[i]: row[i].strip() if i < len(row) else "" for i in range(len(headers))}
                rows.append(row_dict)
        return headers, rows
    
    def _process_file(content: bytes, filename: str) -> tuple[List[str], List[Dict[str, Any]]]:
        """Process file content based on file type."""
        if filename.lower().endswith('.csv'):
            return _process_csv(content)
        elif filename.lower().endswith(('.xlsx', '.xls')):
            return ["Excel file uploaded"], [{"note": "Excel file processing requires additional setup"}]
        else:
            return ["File uploaded"], [{"content": content.decode('utf-8', errors='ignore')[:1000]}]
    
    structured_files = []
    for file in files:
        try:
            content = await file.read()
            await file.seek(0)
            file_name = file.filename or "unknown_file"
            
            headers, file_contents = _process_file(content, file_name)
            structured_files.append({
                "file_name": file_name,
                "file_headers": headers,
                "file_contents": file_contents
            })
            
        except Exception as e:
            logger.error(f"Error processing file {file.filename}: {e}")
            structured_files.append({
                "file_name": file.filename or "unknown_file",
                "file_headers": ["Error"],
                "file_contents": [{"error": f"Failed to process file: {str(e)}"}]
            })
    
    return structured_files



