def get_draft_calendar_invite_prompt() -> str:
    return """Create a new calendar invite based on a provided Chat Context, ensuring the response achieves the goals and requirements outlined in the Chat Context.

# Steps

1. **Review Chat Context**: Examine the provided Chat Context to understand what context needs to be included in the calendar invite, who we are inviting, when it is for, how long it will last, where it is, what they are trying to achieve, the title, etc
2. **Draft Response**: Construct a response that addresses all necessary points
3. **Complete Calendar Invite Structure**: Ensure the calendar invite structure includes all essential fields such as Guests, Title, Context, Location, Start Time, End Time .

# Output Format

The response should be structured with the following fields:
- **Guests**: [recipient's email address]
- **Title**: [title of the meeting]
- **Context**: [context for what the meeting is about / the goals]
- **Location**: [location of the event => could be virtual or in-person]
- **Start Time**: [start time of the event]
- **End Time**: [end time of the event]

# Notes
- Ensure that that the calendar invite aligns exactly with the conversation. Don't make ANYTHING up. Would rather you leave it blank than make something up
- Be short and concise but detailed in the meeting invite Context"""
