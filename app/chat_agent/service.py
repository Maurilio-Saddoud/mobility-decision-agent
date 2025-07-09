"""All business logic + tool functions (async-ready)."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, AsyncIterator, Optional

import pytz
from openai import AsyncOpenAI
from pydantic import BaseModel
from supabase import Client
import os
import time
import asyncio, logging, httpx  
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from app.core.supabase_client import get_supabase_client
from app.core.config import get_settings

from app.api_modules.chat_agent.prompts.orchestrator_system_prompt import get_agent_system_prompt
from app.api_modules.chat_agent.prompts.draft_new_email_prompt import get_draft_new_email_prompt
from app.api_modules.chat_agent.prompts.draft_email_reply_prompt import get_draft_email_reply_prompt
from app.api_modules.chat_agent.prompts.draft_calendar_invite_prompt import get_draft_calendar_invite_prompt
from app.api_modules.chat_agent.schemas import EMAIL_JSON_SCHEMA, AGENT_TOOLS_SCHEMA, CALENDAR_INVITE_JSON_SCHEMA
from app.api_modules.chat_agent.crud import (
    write_message_to_db,
    write_function_call_to_db,
    write_function_call_output_to_db,
    write_reasoning_to_db,
    get_message_count,
    persist_existing_messages,
    save_canvas_draft
)

logger = logging.getLogger(__name__)    

cst = pytz.timezone("America/Chicago")


# ---------------------------------------------------------------------
# OpenAI & Supabase clients
# ---------------------------------------------------------------------
settings = get_settings()
openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
supabase: Client = get_supabase_client()


# ---------------------------------------------------------------------
# Helper + tool funcs
# ---------------------------------------------------------------------
async def draft_new_email(messages: List[Dict[str, Any]], user_info: Optional[Dict[str, Any]] = None) -> str:
    """Drafts a new email based on the messages."""
    logger.info(f"Drafting new email with messages: {messages}")
    system_prompt = get_draft_new_email_prompt()
    
    #Fetch the user's tone profile ## UPDATE TO USE USER ID ##
    user_id = user_info.get("user_id") if user_info else 1
    tone_profile = supabase.table("user_prompt_profile").select("prompt").eq("user_id", user_id).eq("prompt_type", "email").order("created_at", desc=True).limit(1).execute()
    tone_profile = tone_profile.data[0]["prompt"] if tone_profile.data else None
    
    user_message = {
        "role": "user",
        "content": f"----- BEGIN Chat Context:\n{messages}\n\n----- END Chat Context:\n\n----- BEGIN User Tone Profile:\n{tone_profile}\n\n----- END User Tone Profile:"
    }
    
    response = await openai_client.responses.create(
        model="gpt-4.1-mini",
        input=[
            {"role": "system", "content": system_prompt},
            user_message
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "email_schema",
                "strict": True,
                "schema": EMAIL_JSON_SCHEMA
            } 
        },
        reasoning={},
        tools=[],
        temperature=.7,
        max_output_tokens=5000,
        top_p=1,
        store=True
    )
    
    logger.info(f"Drafted new email: {response.output_text}")
    return response.output_text

async def draft_email_reply(messages: List[Dict[str, Any]], user_info: Optional[Dict[str, Any]] = None) -> str:
    """Drafts an email reply based on the messages."""
    logger.info(f"Drafting email reply with messages: {messages}")
    system_prompt = get_draft_email_reply_prompt()  # We can reuse the same prompt for now
    
    #Fetch the user's tone profile ## UPDATE TO USE USER ID ##
    user_id = user_info.get("user_id") if user_info else 1
    tone_profile = supabase.table("user_prompt_profile").select("prompt").eq("user_id", user_id).eq("prompt_type", "email").order("created_at", desc=True).limit(1).execute()
    tone_profile = tone_profile.data[0]["prompt"] if tone_profile.data else None
    
    user_message = {
        "role": "user",
        "content": f"----- BEGIN Chat Context:\n{messages}\n\n----- END Chat Context:\n\n----- BEGIN User Tone Profile:\n{tone_profile}\n\n----- END User Tone Profile:\n\nThis is a reply to an existing email. Please draft a reply that maintains the conversation context."
    }
    
    response = await openai_client.responses.create(
        model="gpt-4.1-mini",   
        input=[
            {"role": "system", "content": system_prompt},
            user_message
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "email_schema",
                "strict": True,
                "schema": EMAIL_JSON_SCHEMA
            } 
        },
        reasoning={},
        tools=[],
        temperature=.7,
        max_output_tokens=5000,
        top_p=1,
        store=True
    )
    
    logger.info(f"Drafted email reply: {response.output_text}")
    return response.output_text

async def draft_calendar_invite(messages: List[Dict[str, Any]], user_info: Optional[Dict[str, Any]] = None) -> str:
    """Drafts a calendar invite based on the messages."""
    logger.info(f"Drafting new calendar invite with messages: {messages}")
    system_prompt = get_draft_calendar_invite_prompt()
    
    user_message = {
        "role": "user",
        "content": f"----- BEGIN Chat Context:\n{messages}\n\n----- END Chat Context"
    }
    
    response = await openai_client.responses.create(
        model="gpt-4.1-mini",
        input=[
            {"role": "system", "content": system_prompt},
            user_message
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "calendar_invite_schema",
                "strict": True,
                "schema": CALENDAR_INVITE_JSON_SCHEMA
            } 
        },
        reasoning={},
        tools=[],
        temperature=.7,
        max_output_tokens=5000,
        top_p=1,
        store=True
    )
    
    logger.info(f"Drafted new calendar invite: {response.output_text}")
    return response.output_text

async def create_canvas(canvas_type: str, messages: List[Dict[str, Any]] = None, user_info: Optional[Dict[str, Any]] = None, conversation_id: Optional[int] = None) -> str:
    """Drafts structured emails, calendar invites, etc."""
    logger.info(f"Creating canvas of type: {canvas_type} with messages: {messages}")
        
    draft_output = None
    
    if canvas_type == "new_email":
        draft_output = await draft_new_email(messages, user_info)
        
    elif canvas_type == "email_reply":
        draft_output = await draft_email_reply(messages, user_info)
        
    elif canvas_type == "calendar_invite":
        draft_output = await draft_calendar_invite(messages, user_info)
        
    else:
        draft_output = f"Created unknown canvas type: {canvas_type}"
    
    # Add canvas_type to the draft_output JSON
    if draft_output and isinstance(draft_output, str):
        try:
            import json
            draft_data = json.loads(draft_output)
            draft_data["canvas_type"] = canvas_type
            draft_output = json.dumps(draft_data)
        except (json.JSONDecodeError, TypeError):
            # If it's not valid JSON, leave it as is
            pass
    
    # Save the canvas draft to the database
    if user_info and user_info.get("user_id") and draft_output:
        await save_canvas_draft(
            conversation_id=conversation_id,
            canvas_type=canvas_type,
            user_id=user_info.get("user_id"),
            user_email=user_info.get("email"),
            draft_data=draft_output
        )
    
    return draft_output

async def edit_canvas(canvas_type: str, messages: List[Dict[str, Any]] = None, user_info: Optional[Dict[str, Any]] = None, conversation_id: Optional[int] = None) -> str:
    """Edits an existing canvas that has been created by create_canvas."""
    logger.info(f"Editing canvas of type: {canvas_type} with messages: {messages}")
    
    # For editing, we essentially re-create the canvas with the updated context
    draft_output = None
    
    if canvas_type == "new_email":
        draft_output = await draft_new_email(messages, user_info)
        
    elif canvas_type == "email_reply":
        draft_output = await draft_email_reply(messages, user_info)
        
    elif canvas_type == "calendar_invite":
        draft_output = await draft_calendar_invite(messages, user_info)
        
    else:
        draft_output = f"Edited unknown canvas type: {canvas_type}"
    
    # Add canvas_type to the draft_output JSON
    if draft_output and isinstance(draft_output, str):
        try:
            import json
            draft_data = json.loads(draft_output)
            draft_data["canvas_type"] = canvas_type
            draft_output = json.dumps(draft_data)
        except (json.JSONDecodeError, TypeError):
            # If it's not valid JSON, leave it as is
            pass
    
    # Save the updated canvas draft to the database
    if user_info and user_info.get("user_id") and draft_output:
        await save_canvas_draft(
            conversation_id=conversation_id,
            canvas_type=canvas_type,
            user_id=user_info.get("user_id"),
            user_email=user_info.get("email"),
            draft_data=draft_output
        )
    
    return draft_output


async def search_web(search_query: str, user_info: Optional[Dict[str, Any]] = None) -> str:
    if not settings.perplexity_api_key:
        logging.error("PERPLEXITY_API_KEY not found")
        return "No confirmed info"

    prompt = (
        "You are Sonar-Pro, an expert finder of information on the web. "
        "Your goal is to find a sufficient response to the below query in as little time as possible.\n\n"
        f"Query: {search_query}"
    )

    headers = {
        "Authorization": f"Bearer {settings.perplexity_api_key}",
        "Content-Type": "application/json",
    }
    data = {
        "model": "sonar-pro",
        "messages": [{"role": "user", "content": prompt}],
        "web_search_options": {
            "search_context_size": "low"
        },
    }

    max_retries = 2
    timeout = httpx.Timeout(40.0)           # 40-second hard cap

    async with httpx.AsyncClient(timeout=timeout, http2=True) as client:
        for attempt in range(max_retries):
            try:
                logging.info("Perplexity attempt %s/%s", attempt + 1, max_retries)
                resp = await client.post(
                    "https://api.perplexity.ai/chat/completions",
                    headers=headers,
                    json=data,
                )

                if resp.status_code == 200:
                    return resp.json()["choices"][0]["message"]["content"]

                logging.error("Perplexity error %s – %s", resp.status_code, resp.text)

            except (httpx.ReadTimeout, httpx.ConnectTimeout):
                logging.warning("Perplexity timed out (try %s)", attempt + 1)
            except httpx.HTTPError as exc:
                logging.error("HTTP error calling Perplexity: %s", exc)

            if attempt < max_retries - 1:
                await asyncio.sleep(2)      # **non-blocking** back-off

    return "No confirmed info"

async def search_calendar(search_start: str, search_end: str, user_info: Optional[Dict[str, Any]] = None) -> str:
    """Allows you to query the user's calendar to understand when they are available or booked for scheduling meetings.
    
    Args:
        search_start: ISO-8601 start time (e.g. '2025-06-01T13:00:00Z')
        search_end:   ISO-8601 end   time (e.g. '2025-06-01T17:00:00Z')
        user_info:    Dict containing at least {"user_id": "<uuid>"}
    """
    # ---------------------------------------------------------------------
    # 0. Validate and format the time parameters
    # ---------------------------------------------------------------------
    try:
        # Parse the input times
        start_dt = datetime.fromisoformat(search_start.replace('Z', '+00:00'))
        end_dt = datetime.fromisoformat(search_end.replace('Z', '+00:00'))
        
        # Ensure they're in UTC
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=pytz.UTC)
        if end_dt.tzinfo is None:
            end_dt = end_dt.replace(tzinfo=pytz.UTC)
            
        # Format in RFC3339 format (YYYY-MM-DDTHH:MM:SSZ)
        search_start = start_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
        search_end = end_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
        
        # Validate that end is after start
        if end_dt <= start_dt:
            return f"Error: search_end ({search_end}) must be after search_start ({search_start})"
            
    except ValueError as e:
        return f"Error: Invalid date format. Expected ISO-8601 (e.g. '2025-06-01T13:00:00Z'). Error: {str(e)}"
    
    # ---------------------------------------------------------------------
    # 1. Fetch the user's calendar integrations from Supabase
    # ---------------------------------------------------------------------
    calendar_integrations = (
        supabase.table("user_integration_connections")
        .select("provider_config_key, connection_id")
        .eq("user_id", user_info.get("user_id"))
        .eq("integration_type", "calendar")
        .execute()
    )

    if not calendar_integrations.data:
        return f"No calendar integrations found for user {user_info.get('user_id')}"

    integration_details = calendar_integrations.data

    # ---------------------------------------------------------------------
    # 2. Pull credentials for every integration from Nango
    # ---------------------------------------------------------------------
    credentials_list: list[dict[str, Any]] = []
    for integration in integration_details:
        connection_id = integration.get("connection_id")
        provider_config_key = integration.get("provider_config_key")

        if not connection_id or not provider_config_key:
            logger.warning(
                f"Missing connection_id or provider_config_key for integration: {integration}"
            )
            continue

        try:
            headers = {
                "Authorization": f"Bearer {settings.nango_secret_key}",
                "Content-Type": "application/json",
            }
            params = {
                "provider_config_key": provider_config_key,
                "force_refresh": False,
                "refresh_token": True,
            }
            url = f"https://api.nango.dev/connection/{connection_id}"
            timeout = httpx.Timeout(30.0)

            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(url, headers=headers, params=params)

            if resp.status_code == 200:
                connection_data = resp.json()
                credentials = connection_data.get("credentials", {})

                credentials_list.append(
                    {
                        "connection_id": connection_id,
                        "provider_config_key": provider_config_key,
                        "provider": connection_data.get("provider"),
                        "credentials": credentials,
                    }
                )

                logger.info("📅 Retrieved credentials for %s", provider_config_key)
            else:
                logger.error(
                    "Failed to get credentials from Nango for %s: %s - %s",
                    connection_id,
                    resp.status_code,
                    resp.text,
                )

        except Exception as e:  # noqa: BLE001
            logger.exception(
                "Error fetching credentials from Nango for %s: %s", connection_id, str(e)
            )

    # ---------------------------------------------------------------------
    # 3. If any credential is for Google Calendar, fetch events
    # ---------------------------------------------------------------------
    all_events: list[dict[str, str]] = []

    for cred in credentials_list:
        if cred.get("provider_config_key") != "google-calendar":
            continue  # only handle Google Calendar here

        access_token: str | None = cred["credentials"].get("access_token")
        refresh_token: str | None = cred["credentials"].get("refresh_token")
        if not access_token:
            logger.warning(
                "No access token present for Google Calendar connection %s",
                cred["connection_id"],
            )
            continue

        try:
            # Create Google API credentials from Nango tokens
            credentials = Credentials(
                token=access_token,
                refresh_token=refresh_token,
                token_uri="https://oauth2.googleapis.com/token",
                client_id=settings.google_client_id,
                client_secret=settings.google_client_secret,
            )
            
            # Build Google Calendar service and fetch events (wrapped to avoid blocking)
            def _fetch_calendar_events():
                calendar_service = build("calendar", "v3", credentials=credentials, cache_discovery=False)
                return calendar_service.events().list(
                    calendarId='primary',
                    timeMin=search_start,
                    timeMax=search_end,
                    singleEvents=True,
                    orderBy='startTime'
                ).execute()
            
            # Run the synchronous API call in a thread pool
            events_result = await asyncio.to_thread(_fetch_calendar_events)
            
            items = events_result.get("items", [])
            for itm in items:
                start = (
                    itm.get("start", {}).get("dateTime")
                    or itm.get("start", {}).get("date")
                    or "unknown-start"
                )
                end = (
                    itm.get("end", {}).get("dateTime")
                    or itm.get("end", {}).get("date")
                    or "unknown-end"
                )
                summary = itm.get("summary", "No Title")
                all_events.append({"start": start, "end": end, "summary": summary})
                
            logger.info(f"📅 Retrieved {len(items)} events from Google Calendar for connection {cred['connection_id']}")
            
        except HttpError as e:
            logger.error(
                "Google Calendar API error for connection %s (%s): %s",
                cred["connection_id"],
                e.resp.status,
                str(e)[:300],
            )
        except Exception as e:  # noqa: BLE001
            logger.exception("Error calling Google Calendar API for connection %s: %s", 
                           cred["connection_id"], str(e))

    # ---------------------------------------------------------------------
    # 4. Produce a tidy, human-readable string of events
    # ---------------------------------------------------------------------
    if all_events:
        all_events.sort(key=lambda ev: ev["start"])
        events_str = "\n".join(
            f"• {ev['start']} – {ev['end']}: {ev['summary']}" for ev in all_events
        )
    else:
        events_str = "No Google Calendar events found in the requested window."

    credentials_summary = (
        f"Retrieved credentials for {len(credentials_list)} out of "
        f"{len(integration_details)} integrations."
    )
    
    logger.info(f"Calendar events between {search_start} and {search_end}: {events_str}")

    return (
        f"Found {len(integration_details)} calendar integrations for user "
        f"{user_info.get('user_id')}. {credentials_summary}\n\n"
        f"Calendar events between {search_start} and {search_end}:\n{events_str}"
    )


async def search_emails(from_email: str, description: str, user_info: Optional[Dict[str, Any]] = None) -> str:
    """Searches through a user's emails for relevant ones"""
    # TODO: Implement actual functionality
    return f"Searching emails from {from_email} for: {description}"

async def get_conversation_context(conversation_id: int, user_id: str) -> Optional[Dict[str, Any]]:
    """Fetch conversation details from Supabase to understand its current status"""
    if not conversation_id:
        return None
    
    try:
        result = supabase.table("conversations").select("*").eq("id", conversation_id).eq("user_id", user_id).single().execute()
        if result.data:
            logger.info(f"📋 Retrieved conversation context for {conversation_id}: status={result.data.get('status')}")
            return result.data
        else:
            logger.warning(f"⚠️ No conversation found for ID {conversation_id}")
            return None
    except Exception as e:
        logger.error(f"❌ Error fetching conversation context for {conversation_id} for user {user_id}: {str(e)}")
        return None

async def promote_conversation_status_to_task(title: str, type: str = None, due_date: str = None, conversation_id: int = None, user_info: Optional[Dict[str, Any]] = None) -> str:
    """Promotes the current conversation to a formal task (changes status from 'active' to 'task')"""
    logger.info(f"Promoting conversation {conversation_id} to task: {title}")
    
    # Check if conversation is already a task
    if conversation_id and user_info:
        existing = await get_conversation_context(conversation_id, user_info.get("user_id"))
        if existing and existing.get("status") == "task":
            logger.warning(f"⚠️ Conversation {conversation_id} is already a task: '{existing.get('title')}'")
            return f"⚠️ This conversation is already a task: '{existing.get('title')}'. Cannot promote again."
    
    # Calculate default due date if not provided
    if not due_date:
        # Default to next business day at 5 PM in user's timezone
        now = datetime.now(timezone.utc)
        tomorrow = now + timedelta(days=1)
        # Set to 5 PM (17:00) - could be made configurable per user
        default_due = tomorrow.replace(hour=17, minute=0, second=0, microsecond=0)
        due_date = default_due.isoformat()
    
    # Prepare update data
    update_data = {
        "title": title,
        "status": "task",
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    if type:
        update_data["type"] = type
    if due_date:
        update_data["due_date"] = due_date
    
    try:
        # Update the conversation in Supabase
        result = supabase.table("conversations").update(update_data).eq("id", conversation_id).execute()
        
        if result.data:
            logger.info(f"✅ Successfully promoted conversation {conversation_id} to task: '{title}'")
            return f"✅ Conversation promoted to task: '{title}' (Due: {due_date})"
        else:
            logger.error(f"❌ Failed to promote conversation {conversation_id} - no data returned")
            return f"❌ Failed to promote conversation to task"
            
    except Exception as e:
        logger.error(f"❌ Error promoting conversation {conversation_id} to task: {str(e)}")
        return f"❌ Error promoting conversation to task: {str(e)}"

async def update_conversation(title: str = None, type: str = None, due_date: str = None, conversation_id: int = None, user_info: Optional[Dict[str, Any]] = None) -> str:
    """Updates metadata of the current conversation (does NOT change status)"""
    logger.info(f"Updating conversation {conversation_id} with changes: title={title}, type={type}, due_date={due_date}")
    
    # Verify conversation exists
    if conversation_id and user_info:
        existing = await get_conversation_context(conversation_id, user_info.get("user_id"))
        if not existing:
            logger.error(f"❌ Conversation {conversation_id} not found")
            return f"❌ Conversation not found"
    else:
        logger.error(f"❌ Missing conversation_id or user_info for conversation update")
        return f"❌ Cannot update conversation - missing required information"
    
    # Build update data with only provided fields
    update_data = {
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    changes = []
    if title:
        update_data["title"] = title
        changes.append(f"title to '{title}'")
    if type:
        update_data["type"] = type
        changes.append(f"type to '{type}'")
    if due_date:
        update_data["due_date"] = due_date
        changes.append(f"due date to '{due_date}'")
    
    if not changes:
        return "ℹ️ No changes specified for conversation update"
    
    try:
        # Update the conversation in Supabase
        result = supabase.table("conversations").update(update_data).eq("id", conversation_id).execute()
        
        if result.data:
            changes_text = ", ".join(changes)
            logger.info(f"✅ Successfully updated conversation {conversation_id}: {changes_text}")
            return f"✅ Conversation updated: {changes_text}"
        else:
            logger.error(f"❌ Failed to update conversation {conversation_id} - no data returned")
            return f"❌ Failed to update conversation"
            
    except Exception as e:
        logger.error(f"❌ Error updating conversation {conversation_id}: {str(e)}")
        return f"❌ Error updating conversation: {str(e)}"

FUNCTION_REGISTRY = {
    "create_canvas": create_canvas,
    "edit_canvas": edit_canvas,
    "search_web": search_web,
    "search_calendar": search_calendar,
    "search_emails": search_emails,
    "promote_conversation_status_to_task": promote_conversation_status_to_task,
    "update_conversation": update_conversation,
}


# ---------------------------------------------------------------------
# Database persistence helper functions
# ---------------------------------------------------------------------
async def run_chat_cycle_stream(
    messages: List[Dict[str, Any]], 
    user_info: Optional[Dict[str, Any]] = None,
    model: str = "o4-mini",  # Default to o4-mini, but allow easy switching
    conversation_id: Optional[int] = None  # Add conversation_id parameter
) -> AsyncIterator[str]:
    """
    Stream assistant output and resolve function calls in real time,
    100 % aligned with the official Responses-API event names.
    Now also appends the **final assistant reply** to `messages`
    before finishing the stream.
    
    Supports both reasoning models (o4-mini, o3-mini, etc.) and non-reasoning models (gpt-4.1-mini, etc.)
    
    For reasoning models, uses encrypted reasoning content for ZDR compliance and better data retention.
    This ensures no intermediate reasoning state is persisted on OpenAI's servers.
    
    All messages and function calls are persisted to the conversation_messages table.
    
    Args:
        messages: List of message dictionaries
        conversation_id: ID of the conversation to persist messages to
        user_info: Optional dictionary containing user information to include in the system prompt
        model: Model name to use (e.g., "o4-mini", "gpt-4.1-mini")
        conversation_id: Optional conversation ID to pass to functions that need it (like promote_conversation_status_to_task)
    """
    logging.info(f"◆ chat/stream started with model: {model}, conversation_id: {conversation_id}")

    # Extract user_id for database operations
    user_id = user_info.get("user_id") if user_info else None
    if not user_id:
        logger.error("No user_id provided for database persistence")
        raise ValueError("user_info must contain 'user_id' for database persistence")

    # Persist existing messages to database (if any)
    await persist_existing_messages(conversation_id, user_id, messages)

    # Detect if this is a reasoning model (models starting with 'o' like o4-mini, o3-mini)
    is_reasoning_model = model.startswith('o') and ('mini' in model.lower() or model.startswith('o4') or model.startswith('o3'))
    logging.info(f"🧠 Reasoning model detected: {is_reasoning_model} (using encrypted content for ZDR compliance)")

    # Fetch conversation context if conversation_id is provided
    conversation_context = None
    if conversation_id and user_info:
        conversation_context = await get_conversation_context(conversation_id, user_info.get("user_id"))

    # ensure system prompt with user info and conversation context if provided
    if not messages or messages[0].get("role") not in ["system", "developer"]:
        system_prompt = get_agent_system_prompt(user_info, conversation_id, conversation_context)
        
        # Construct system message with appropriate role and content format
        system_message = {
            "role": "developer" if is_reasoning_model else "system",
            "content": system_prompt
        }
        messages = [system_message] + messages

    tools_used: list[str] = []
    reasoning_items: list[dict] = []
    # track which reasoning items have been persisted to avoid duplicates
    persisted_reasoning_ids: set[str] = set()

    while True:
        # Build API call parameters based on model type
        api_params = {
            "model": model,
            "input": messages,
            "tools": AGENT_TOOLS_SCHEMA,
            "stream": True,
            "temperature": 1,
            "max_output_tokens": 100_000,
            "store": False,  # Required for encrypted reasoning content and ZDR compliance
        }
        
        # Only add reasoning parameter and encrypted content for reasoning models
        if is_reasoning_model:
            api_params["reasoning"] = {"effort": "low"}  # Remove summary: "auto" since we're using encrypted content
            api_params["include"] = ["reasoning.encrypted_content"]  # Request encrypted reasoning content

        stream = await openai_client.responses.create(**api_params)

        partial_calls: dict[int, dict[str, str]] = {}
        assistant_accum: str = ""  # ← new collector for assistant text

        async for ev in stream:
            et = ev.type

            # ───────────────────────────────────────── text streaming
            if et == "response.output_text.delta":
                delta: str = ev.delta
                assistant_accum += delta
                yield f"data:{json.dumps({'type': 'text', 'content': delta})}\n\n"

            # ───────────────────────────────────────── new output item
            elif et == "response.output_item.added":
                if ev.item.type == "function_call":
                    partial_calls[ev.output_index] = {
                        "name": ev.item.name,
                        "arguments": "",
                        "call_id": ev.item.call_id,
                        "item_id": ev.item.id,
                    }
                    yield f"data:{json.dumps({'type': 'function_call_start', 'data': {'type': 'function_call', 'name': ev.item.name, 'call_id': ev.item.call_id, 'id': ev.item.id, 'arguments': ev.item.arguments}})}\n\n"
                    logging.info(f"📞 new function skeleton → {ev.item.name}")
                    
                # ⭐️ capture reasoning item with encrypted content immediately
                elif ev.item.type == "reasoning" and is_reasoning_model:
                    reasoning_message = {
                        "type": "reasoning", 
                        "id": ev.item.id,
                        "summary": [],  # Always include summary field (required by API schema)
                    }
                    
                    # Yield reasoning start to client with initial data
                    yield f"data:{json.dumps({'type': 'reasoning_start', 'data': reasoning_message})}\n\n"
                    # Include encrypted content (primary method for ZDR compliance)
                    if getattr(ev.item, "encrypted_content", None):
                        reasoning_message["encrypted_content"] = ev.item.encrypted_content
                        logging.info(f"🔐 encrypted reasoning content captured for {ev.item.id}")
                    else:
                        logging.warning(f"⚠️ No encrypted content found for reasoning item {ev.item.id}")

                    reasoning_items.append(reasoning_message)
                    messages.append(reasoning_message)  # required for next turn
                    
                    # 💾 Persist encrypted reasoning item immediately to maintain chronological order
                    # Only persist if this reasoning item hasn't been persisted before
                    if ev.item.id not in persisted_reasoning_ids:
                        await write_reasoning_to_db(
                            conversation_id=conversation_id,
                            user_id=user_id,
                            reasoning_content=reasoning_message,
                        )
                        persisted_reasoning_ids.add(ev.item.id)
                        logging.info(f"🧠 persisted encrypted reasoning item: {ev.item.id}")
                    
                    # Yield reasoning completion to client
                    yield f"data:{json.dumps({'type': 'reasoning_done', 'data': reasoning_message})}\n\n"
                    logging.info(f"🧠 reasoning item added → {ev.item.id}")

            # ───────────────────────────────────────── reasoning summary events (not used with encrypted content)
            # Note: When using encrypted reasoning content, summary events are not generated
            # The encrypted content is captured directly in the response.output_item.added event above
            # ───────────────────────────────────────── arg chunk
            elif et == "response.function_call_arguments.delta":
                idx = ev.output_index
                if idx in partial_calls:
                    partial_calls[idx]["arguments"] += ev.delta

            # ───────────────────────────────────────── arg done
            elif et == "response.function_call_arguments.done":
                idx = ev.output_index
                call = partial_calls.get(idx)
                if not call:
                    logging.warning("⚠️ arguments.done without prior add — skipping")
                    continue

                func_name = call["name"]
                func_args = call["arguments"] or "{}"
                logging.info(f"⚙️ executing {func_name}({func_args})")

                # 💾 Persist function call to database (when it kicks off)
                await write_function_call_to_db(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    function_name=func_name,
                    arguments=func_args,
                    id=call["item_id"],
                    call_id=call["call_id"]
                )

                # Handle function calls with appropriate parameters
                if func_name == "create_canvas" or func_name == "edit_canvas":
                    # Remove system message if it exists at the start
                    filtered_messages = messages.copy()  # Create a copy to avoid modifying the original
                    if filtered_messages and filtered_messages[0].get("role") == "system":
                        filtered_messages.pop(0)
                    result = await FUNCTION_REGISTRY[func_name](**json.loads(func_args), messages=filtered_messages, user_info=user_info, conversation_id=conversation_id)
                elif func_name == "promote_conversation_status_to_task" or func_name == "update_conversation":
                    # Pass conversation_id to conversation functions
                    result = await FUNCTION_REGISTRY[func_name](**json.loads(func_args), conversation_id=conversation_id, user_info=user_info)
                else:
                    result = await FUNCTION_REGISTRY[func_name](**json.loads(func_args), user_info=user_info)

                yield f"data:{json.dumps({'type': 'function_call_result', 'name': func_name, 'data': {'type': 'function_call_output', 'output': result, 'call_id': call['call_id']}})}\n\n"

                # 💾 Persist function output to database (after execution completes)
                await write_function_call_output_to_db(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    output=json.dumps(result),
                    call_id=call["call_id"]
                )

                # No need to add reasoning items here - they're added directly when reasoning items are created with encrypted content
                
                messages.extend(
                    [
                        {
                            "type": "function_call",
                            "id": call["item_id"],
                            "call_id": call["call_id"],
                            "name": func_name,
                            "arguments": func_args,
                        },
                        {
                            "type": "function_call_output",
                            "call_id": call["call_id"],
                            "output": json.dumps(result),
                        },
                    ]
                )
                tools_used.append(func_name)
                logging.info(f"↻ tool {func_name} done → looping again")
                break  # re-enter while-loop with enriched context

            # ───────────────────────────────────────── stream finished
            elif et == "response.completed":
                # 🆕  append final assistant reply to context and persist to database
                if assistant_accum.strip():
                    assistant_message = {"role": "assistant", "content": assistant_accum}
                    messages.append(assistant_message)
                    
                    # 💾 Persist assistant response to database
                    await write_message_to_db(
                        conversation_id=conversation_id,
                        user_id=user_id,
                        role="assistant",
                        content=assistant_message,
                    )



                logging.info(f"◆ stream finished – tools used {tools_used}")
                print(messages)
                yield f"data:{json.dumps({'type': 'done', 'data': {'tools_used': tools_used, 'messages': messages}})}\n\n"
                return

            # ───────────────────────────────────────── other events
            else:
                pass  # unhandled
