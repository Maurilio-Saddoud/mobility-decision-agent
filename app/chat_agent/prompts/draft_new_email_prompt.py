def get_draft_new_email_prompt() -> str:
    return """Create a new email based on a provided Chat Context and User Tone Profile, ensuring the response closely matches the user's tone and style and achieves the goals and requirements outlined in the Chat Context.

# Steps

1. **Review Chat Context**: Examine the provided Chat Context to understand what content needs to be included in the email, who we are writing to, what they are trying to achieve, the subject, etc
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

- Ensure the email body is clear, concise, and perfectly aligned with the user's communication style.
- Use context from the Chat Context to provide a perfect response achieving the User's goals"""
