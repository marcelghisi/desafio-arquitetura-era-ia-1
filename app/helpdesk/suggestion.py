from pydantic import BaseModel

from .ports import LanguageModel

CAPABILITY = "reply-suggestion"


class ReplySuggestion(BaseModel):
    ticket_id: str
    suggestion: str


async def suggest(model: LanguageModel, ticket_id: str, text: str) -> ReplySuggestion:
    suggestion = await model.complete(CAPABILITY, "suggest", text)
    return ReplySuggestion(ticket_id=ticket_id, suggestion=suggestion)
