from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse
import logging
from .schemas import ChatRequest
from .service import run_chat_cycle_stream
from app.core.auth import verify_supabase_token

router = APIRouter()

@router.post("/stream")
async def chat_stream(request: Request, payload: ChatRequest):
    """
    Stream chat responses back to the client in real-time.
    
    Args:
        request: FastAPI Request object containing headers
        payload: ChatRequest containing messages and temperature
        
    Returns:
        StreamingResponse: Server-sent events stream of the assistant's response
    """
    # Verify the token and get user information
    user_info = await verify_supabase_token(request)
    logging.info(f"Processing chat request for user: {user_info}")
    
    # model = "gpt-4.1-mini"
    model = "o4-mini"
        
    async def event_gen():
        logging.info("Starting event generator")
        try:
            async for chunk in run_chat_cycle_stream(
                payload.messages, user_info, model, payload.conversation_id
            ):
                logging.debug(f"Yielding chunk: {chunk[:100]}...")  # Log first 100 chars of chunk
                yield chunk
            logging.info("Event generator completed successfully")
        except Exception as e:
            logging.error(f"Error in event generator: {str(e)}", exc_info=True)
            raise

    logging.info("Returning StreamingResponse")
    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    ) 