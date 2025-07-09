from fastapi import APIRouter, HTTPException, Form, File, UploadFile
from fastapi.responses import StreamingResponse
import logging
import json
from typing import Optional, List, Dict
from .service import run_orchestrator_stream

router = APIRouter()


@router.post("/stream")
async def chat_stream(
    input: str = Form(...),
    model: str = Form(default="o4-mini"),
    previous_response_id: Optional[str] = Form(None),
    files: List[UploadFile] = File(default=[])
):
    """
    Stream chat responses using OpenAI Responses API.

    Args:
        input: User message content
        model: Model name to use
        previous_response_id: ID of previous response for conversation continuity
        file_ids: JSON string of existing file IDs to include
        file_headers: JSON string of file headers to include
        tools: JSON string of tools to enable
        include: JSON string of fields to include in response
        files: Optional uploaded files
        
    Returns:
        Streaming response with conversation data and file headers
    """
    try:
        # Call the service function
        response_stream = run_orchestrator_stream(
            query=input,
            previous_response_id=previous_response_id,
            files=files
        )

        return StreamingResponse(
            response_stream,
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"  # Disable nginx buffering
            }
        )

    except json.JSONDecodeError as e:
        logging.error(f"JSON parsing error: {e}")
        raise HTTPException(
            status_code=422, 
            detail=f"Invalid JSON in form fields: {e}"
        )
    except Exception as e:
        logging.error(f"Error in chat_stream: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
