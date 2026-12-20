from fastapi import APIRouter, HTTPException
from litellm.exceptions import ServiceUnavailableError, RateLimitError, Timeout

from schemas.ai import ChatRequest
from services.ai_service import generate_response

router = APIRouter(prefix="/ai", tags=["AI"])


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
