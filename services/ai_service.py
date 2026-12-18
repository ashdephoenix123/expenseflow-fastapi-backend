import os
from litellm import acompletion

async def generate_response(prompt: str):
    response = await acompletion(
        model=os.environ["AI_MODEL"],
        messages=[
            {
                "role": "system",
                "content": "You are a helpful financial assistant."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        max_tokens=1000,
        timeout=30,
        num_retries=2
    )

    return response.choices[0].message.content