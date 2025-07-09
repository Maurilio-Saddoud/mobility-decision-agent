"""CRUD operations for chat agent conversations and messages."""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from app.core.supabase_client import get_supabase_client
from app.tasks.services.gmail_service import create_reply_draft

logger = logging.getLogger(__name__)
supabase = get_supabase_client()


# ---------------------------------------------------------------------
# Message CRUD operations
# ---------------------------------------------------------------------
async def write_message_to_db(
    conversation_id: int,
    user_id: str,
    role: str,
    content: dict,
) -> Optional[int]:
    """Write a single message to the conversation_messages table."""
    try:
        result = supabase.table("conversation_messages").insert({
            "conversation_id": conversation_id,
            "user_id": user_id,
            "role": role,
            "content": content,
        }).execute()
        
        if result.data:
            message_id = result.data[0]["id"]
            logger.info(f"💾 Wrote {role} message to DB: {message_id}")
            return message_id
        else:
            logger.error(f"Failed to write {role} message to DB: no data returned")
            return None
            
    except Exception as e:
        logger.error(f"Error writing {role} message to DB: {str(e)}")
        return None


async def write_function_call_to_db(
    conversation_id: int,
    user_id: str,
    function_name: str,
    arguments: str,
    call_id: str,
    id: str
) -> Optional[int]:
    """Write a function call message to the database."""
    content = {
        "type": "function_call",
        "id": id,
        "call_id": call_id,
        "name": function_name,
        "arguments": arguments, 
    }
    
    return await write_message_to_db(
        conversation_id=conversation_id,
        user_id=user_id,
        role="function_call",
        content=content,
    )


async def write_function_call_output_to_db(
    conversation_id: int,
    user_id: str,
    output: str,
    call_id: str
) -> Optional[int]:
    """Write a function output message to the database."""
    content = {
        "type": "function_call_output",
        "call_id": call_id,
        "output": output,
    }
    
    return await write_message_to_db(
        conversation_id=conversation_id,
        user_id=user_id,
        role="function_call_output",
        content=content,
    )


async def write_reasoning_to_db(
    conversation_id: int,
    user_id: str,
    reasoning_content: dict
) -> Optional[int]:
    """Write a reasoning item to the database."""
    # reasoning_content already contains all the correct fields including "type": "reasoning"
    return await write_message_to_db(
        conversation_id=conversation_id,
        user_id=user_id,
        role="reasoning",
        content=reasoning_content,  # Pass directly without modification
    )


async def get_message_count(
    conversation_id: int,
    user_id: str
) -> int:
    """Get the total number of messages in a conversation."""
    try:
        result = (
            supabase.table("conversation_messages")
            .select("id", count="exact")
            .eq("conversation_id", conversation_id)
            .eq("user_id", user_id)
            .execute()
        )
        
        return result.count or 0
        
    except Exception as e:
        logger.error(f"Error getting message count: {str(e)}")
        return 0


async def persist_existing_messages(
    conversation_id: int,
    user_id: str,
    messages: List[Dict[str, Any]]
) -> None:
    """Persist any existing messages that aren't already in the database.
    This is useful for the first call or when messages are passed in from external sources.
    """
    try:
        # Get existing message count for this conversation
        existing_count = await get_message_count(conversation_id, user_id)
        # If we have fewer messages in DB than in the messages array, persist the difference
        if len(messages) > existing_count:
            messages_to_persist = messages[existing_count:]
            
            for msg in messages_to_persist:
                role = msg.get("role", "unknown")

                # Skip system messages as they're usually dynamic/generated
                if role == "system":
                    continue
                    
                await write_message_to_db(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    role=role,
                    content=msg,
                )
                
        logger.info(f"💾 Persisted {len(messages) - existing_count} existing messages to DB")
        
    except Exception as e:
        logger.error(f"Error persisting existing messages: {str(e)}")


# ---------------------------------------------------------------------
# Canvas CRUD operations
# ---------------------------------------------------------------------
async def save_canvas_draft(conversation_id: Optional[int], canvas_type: str, user_id: str, user_email: str, draft_data: str) -> None:
    """Save a canvas draft to the canvas_drafts table."""
    logger.info(f"📝 Starting save_canvas_draft for user {user_id}, canvas_type: {canvas_type}")
    try:
        # Parse the draft_data to ensure it's valid JSON before storing
        logger.debug(f"Attempting to parse draft_data JSON for user {user_id}")
        parsed_data = json.loads(draft_data)
        logger.debug("Successfully parsed draft_data JSON")
        
        insert_data = {
            "conversation_id": conversation_id,
            "canvas_type": canvas_type, 
            "user_id": user_id,
            "data": parsed_data
        }
        
        logger.info(f"💾 Saving canvas draft to database for user {user_id}, type: {canvas_type}")
        result = supabase.table("canvas_drafts").insert(insert_data).execute()
        logger.info(f"✅ Successfully saved canvas draft to database")
        
        # We want to actually insert this draft into the platform (ie google mail, calendar, etc)
        if canvas_type == "email_reply":
            logger.info(f"📧 Processing new email draft for user {user_id}")
            result_link = supabase.table("conversation_links").select("*").eq("conversation_id", conversation_id).eq("source", "google-mail").eq("user_id", user_id).execute()
            
            if not result_link.data:
                logger.warning(f"⚠️ No conversation link found for conversation_id {conversation_id} and user {user_id}")
                return
                
            logger.debug(f"Found conversation link data: {result_link.data[0]}")
            message_id = result_link.data[0].get("details", {}).get("message_id")
            thread_id = result_link.data[0].get("details", {}).get("thread_id")
            
            if not message_id:
                logger.warning(f"⚠️ No message_id found in conversation link details for user {user_id}")
                return
                
            logger.info(f"💾 Creating/updating Gmail draft for message {message_id} in thread {thread_id}")
            create_reply_draft(user_id, message_id, user_email, parsed_data, thread_id)
            logger.info(f"✅ Successfully created/updated Gmail draft")
        else:
            logger.info(f"Canvas type {canvas_type} does not require platform integration")
        
    except json.JSONDecodeError as e:
        logger.error(f"❌ Invalid JSON in canvas draft data: {e}")
        raise
    except Exception as e:
        logger.error(f"❌ Error saving canvas draft: {e}")
        raise
