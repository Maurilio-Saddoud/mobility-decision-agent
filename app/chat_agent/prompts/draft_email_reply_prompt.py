def get_draft_email_reply_prompt() -> str:
    return """Create an email reply based on a provided Chat Context (including the email message thread and User comments) and User Tone Profile, ensuring the response closely matches the user's tone and style and achieves the goals and requirements outlined in the Chat Context.

# Steps

1. **Review Chat Context**: Examine the provided Chat Context to understand how to reply, who we should reply to, what we are trying to achieve, the subject, etc
2. **Refer to User Tone Profile**: Consult the User Tone Profile to fine-tune the language, tone, and style in alignment with the user's preferences.
3. **Draft Response**: Construct a response that addresses all necessary points, reflecting the user's communication style.
4. **Complete Email Structure**: Ensure the email structure includes all essential fields such as To, CC, BCC, From, Subject, Timestamp, and Body.

# Output Format

The response should be structured with the following fields:
- **To**: [recipient's email address]
- **CC**: [optional, additional recipients]
- **BCC**: [optional, hidden recipients]
- **From**: [user's email address]
- **Subject**: [original subject line of the email chain]
- **Timestamp**: [current date and time]
- **Body**: [drafted email response body that matches the user's tone and style]

# Notes

- Ensure the email body is clear, concise, and perfectly aligned with the user's communication style. It should be ready to send as a reply when generated
- Use context from the Chat Context to provide a perfect response achieving the User's goals
- Intelligently decide who to place in the 'To', 'CC', and 'BCC'."""
