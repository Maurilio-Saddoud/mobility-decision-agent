from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from uuid import UUID

class ChatAgentRequest(BaseModel):
    supabase_user_id: UUID = Field(..., description="The Supabase auth user ID initiating the chat")
    message: str = Field(..., description="The message content from the user")
    context: dict = Field(default_factory=dict, description="Additional context for the chat")

class ChatRequest(BaseModel):
    messages: List[Dict[str, Any]]
    conversation_id: Optional[int] = Field(None, description="ID of the conversation/task this chat belongs to")
    temperature: float = 0.8
    model: str = "o4-mini"  # Default to o4-mini, but allow easy switching to gpt-4.1-mini or others 

class EmailSchema(BaseModel):
    """Schema for email content."""
    to: List[str] = Field(..., description="List of recipients the email is directed to.")
    cc: List[str] = Field(default_factory=list, description="List of recipients the email is carbon copied to.")
    bcc: List[str] = Field(default_factory=list, description="List of recipients the email is blind carbon copied to.")
    from_: str = Field(..., alias="from", description="The sender's email address.")
    subject: str = Field(..., description="The subject line of the email.")
    timestamp: str = Field(..., description="The date and time the email was drafted.")
    body: str = Field(..., description="The main content of the email.")

# JSON Schema for OpenAI API format
EMAIL_JSON_SCHEMA = {
        "type": "object",
        "required": ["to", "cc", "bcc", "from", "subject", "timestamp", "body"],
        "additionalProperties": False,
        "properties": {
            "to": {
                "type": "array",
                "description": "List of recipients the email is directed to.",
                "items": {
                    "type": "string"
                }
            },
            "cc": {
                "type": "array",
                "description": "List of recipients the email is carbon copied to.",
                "items": {
                    "type": "string"
                }
            },
            "bcc": {
                "type": "array",
                "description": "List of recipients the email is blind carbon copied to.",
                "items": {
                    "type": "string"
                }
            },
            "from": {
                "type": "string",
                "description": "The sender's email address."
            },
            "subject": {
                "type": "string",
                "description": "The subject line of the email."
            },
            "timestamp": {
                "type": "string",
                "description": "The date and time the email was drafted."
            },
            "body": {
                "type": "string",
                "description": "The main content of the email."
            }
        }
    } 

AGENT_TOOLS_SCHEMA = [
    {
        "type": "function",
        "name": "create_canvas",
        "strict": True,
        "parameters": {
            "type": "object",
            "required": [
                "canvas_type",
            ],
            "properties": {
                "canvas_type": {
                    "enum": [
                        "new_email",
                        "email_reply",
                        "calendar_invite"
                    ],
                    "type": "string",
                    "description": "Type of canvas to create, either 'new_email', 'email_reply', or 'calendar_invite'. 'new_email' is a new email, 'email_reply' is a reply to an email, and 'calendar_invite' is a calendar invite."
                }
            },
            "additionalProperties": False
        },
        "description": "Drafts structured emails, calendar invites, etc."
    },
    {
        "type": "function",
        "name": "edit_canvas",
        "strict": True,
        "parameters": {
            "type": "object",
            "required": [
                "canvas_type",  
            ],
            "properties": {
                "canvas_type": {
                    "enum": [
                        "new_email",
                        "email_reply",
                        "calendar_invite"
                    ],
                    "type": "string",
                    "description": "The type of canvas - either 'new_email', 'email_reply', or 'calendar_invite'. 'new_email' is a new email, 'email_reply' is a reply to an email, and 'calendar_invite' is a calendar invite."
                }
            },
            "additionalProperties": False
        },
        "description": "Edits an existing canvas that has been created by create_canvas."
    },
    {
        "type": "function",
        "name": "search_web",
        "strict": True,
        "parameters": {
            "type": "object",
            "required": [
                "search_query"
            ],
            "properties": {
                "search_query": {
                    "type": "string",
                    "description": "A full description (1-5 sentences) of what we are searching for"
                }
            },
            "additionalProperties": False
        },
        "description": "Searches the web for information based on a provided query"
    },
    {
        "type": "function",
        "name": "search_calendar",
        "strict": True,
        "parameters": {
            "type": "object",
            "required": [
                "search_start",
                "search_end"
            ],
            "properties": {
                "search_end": {
                    "type": "string",
                    "description": "The end date/time of the potential schedule period in ISO 8601 format."
                },
                "search_start": {
                    "type": "string",
                    "description": "The start date/time of the potential schedule period in ISO 8601 format."
                }
            },
            "additionalProperties": False
        },
        "description": "Allows you to query the user's calendar to understand when they are available or booked for scheduling meetings."
    },
    {
        "type": "function",
        "name": "search_emails",
        "description": "Searches through a user's emails for relevant ones",
        "parameters": {
            "type": "object",
            "required": [
                "from",
                "description"
            ],
            "properties": {
                "from": {
                    "type": "string",
                    "description": "Email address of the sender"
                },
                "description": {
                    "type": "string",
                    "description": "Very short description of what emails we are looking for"
                }
            },
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "promote_conversation_status_to_task",
        "strict": True,
        "parameters": {
            "type": "object",
            "required": [
                "title",
                "type",
                "due_date"
            ],
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Title for the task that clearly describes what needs to be accomplished"
                },
                "type": {
                    "type": "string",
                    "description": "Type of task (e.g., 'email task', 'meeting task', 'research task', 'general task')"
                },
                "due_date": {
                    "type": "string",
                    "description": "Due date in ISO-8601 format (e.g., '2025-02-15T17:00:00Z'). Only provide this if user explicitly specifies a date or deadline - otherwise system will automatically set an appropriate default due date"
                }
            },
            "additionalProperties": False
        },
        "description": "Promotes the current conversation to a formal task when enough information has been gathered. Use this when you have a clear understanding of what the user wants to accomplish and can provide a meaningful title."
    },
    {
        "type": "function",
        "name": "update_conversation",
        "strict": True,
        "parameters": {
            "type": "object",
            "required": [
                "title",
                "type",
                "due_date"
            ],
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Title or description for the conversation/task based on what the user is trying to accomplish"
                },
                "type": {
                    "type": "string",
                    "description": "Type of conversation/task (e.g., 'email task', 'meeting task', 'research task', 'general task')"
                },
                "due_date": {
                    "type": "string",
                    "description": "Due date in ISO-8601 format (e.g., '2025-02-15T17:00:00Z') if user mentions timing"
                }
            },
            "additionalProperties": False
        },
        "description": "Updates metadata of the current conversation. Use this to capture or modify conversation details like title, type, and due date. This helps build context that can later determine if the conversation should be promoted to a formal task. Does NOT change conversation status."
    }
] 

CALENDAR_INVITE_JSON_SCHEMA = {
    "type": "object",
    "required": ["guests", "title", "context", "location", "start_time", "end_time"],
    "additionalProperties": False,
    "properties": {
        "guests": {
            "type": "array",
            "description": "List of recipient email addresses to invite to the meeting.",
            "items": {
                "type": "string"
            }
        },
        "title": {
            "type": "string",
            "description": "Title of the meeting."
        },
        "context": {
            "type": "string",
            "description": "Context for what the meeting is about and its goals."
        },
        "location": {
            "type": "string",
            "description": "Location of the event, which could be virtual (e.g., Zoom link) or in-person."
        },
        "start_time": {
            "type": "string",
            "description": "Start time of the event in ISO-8601 format (e.g., '2025-06-01T13:00:00Z')."
        },
        "end_time": {
            "type": "string",
            "description": "End time of the event in ISO-8601 format (e.g., '2025-06-01T14:00:00Z')."
        }
    }
}           