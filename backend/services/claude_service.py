import json

import anthropic
from dotenv import load_dotenv
from fastapi import HTTPException

from services.ai_service import SYSTEM_PROMPT, RESULT_SCHEMA, TIMEOUT_SECONDS

load_dotenv()

client = anthropic.Anthropic(timeout=TIMEOUT_SECONDS, max_retries=0)

MODEL = "claude-haiku-5-5"

def ask_ai(image_data):
    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=4000,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": image_data,
                            },
                        },
                        {"type": "text", "text": "Describe the visible skin concerns in this photo."},
                    ],
                }
            ],
            output_config={"format": {"type": "json_schema", "schema": RESULT_SCHEMA}},
        )
    except anthropic.AuthenticationError:
        raise HTTPException(500, "The AI key is wrong or missing. Check the .env file.")
    except anthropic.APITimeoutError:
        raise HTTPException(504, "The AI took too long to answer. Try again in a minute.")
    except anthropic.APIConnectionError:
        raise HTTPException(503, "Could not connect to the AI service. Check the internet.")
    except anthropic.APIStatusError:
        raise HTTPException(502, "The AI service had a problem. Try again in a minute.")

    if response.stop_reason != "end_turn":
        raise HTTPException(502, "The AI could not analyse this photo. Try a different photo.")

    reply_text = ""
    for block in response.content:
        if block.type == "text":
            reply_text = block.text
    
    try:
        result = json.loads(reply_text)
    except json.JSONDecodeError:
        raise HTTPException(502, "The AI gave a reply that could not be read. Please try again.")
    
    for key in RESULT_SCHEMA["required"]:
        if key not in result:
            raise HTTPException(502, "The AI reply was missing some information. Please try again.")
    
    if not result["face_found"]:
        raise HTTPException(400, "No clear face found. Use a photo of one face looking at the camera.")

    if result["skin_health_score"] < 0 or result["skin_health_score"] > 100:
        raise HTTPException(502, "The AI gave an invalid score. Please try again.")

    return result
