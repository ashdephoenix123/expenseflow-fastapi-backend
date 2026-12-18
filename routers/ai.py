from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from services.ai_service import generate_response
from litellm.exceptions import (
    ServiceUnavailableError,
    RateLimitError,
    Timeout
)

router = APIRouter(prefix="/ai", tags=["AI"])

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)

@router.post("/chat")
async def chat(request: ChatRequest):
    try:
        response = await generate_response(request.message)
        return {"response": response}
    
    except ServiceUnavailableError:
        raise HTTPException(
            status_code=503,
            detail="AI service is temporarily unavailable."
        )

    except RateLimitError:
        raise HTTPException(
            status_code=429,
            detail="AI service rate limit exceeded."
        )

    except Timeout:
        raise HTTPException(
            status_code=504,
            detail="AI service timed out."
        )