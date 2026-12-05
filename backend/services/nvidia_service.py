import json
import os

import openai
from dotenv import load_dotenv
from fastapi import HTTPException

from services.ai_service import SYSTEM_PROMPT, RESULT_SCHEMA, TIMEOUT_SECONDS

load_dotenv()

client = openai.OpenAI(
    base_url="https://integrate.api.nvidia.com/v1",
    api_key=os.getenv("NVIDIA_API_KEY"),
    timeout=TIMEOUT_SECONDS,
    max_retries=0,
)

MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"



def ask_ai(image_data):
    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=4000,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_data}},
                        {"type": "text", "text": "Describe the visible skin concerns in this photo."},
                    ],
                },
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {"name": "skin_result", "schema": RESULT_SCHEMA, "strict": True},
            },
        )
    except (openai.AuthenticationError, openai.PermissionDeniedError):
        raise HTTPException(500, "The NVIDIA key is wrong or missing. Check the .env file.")
    except openai.APITimeoutError:
        raise HTTPException(504, "NVIDIA took too long to answer. Try again in a minute.")
    except openai.APIConnectionError:
        raise HTTPException(503, "Could not connect to NVIDIA. Check the internet.")
    except openai.APIStatusError:
        raise HTTPException(502, "The NVIDIA service had a problem. Try again in a minute.")

    choice = response.choices[0]
    if choice.finish_reason != "stop":
        raise HTTPException(502, "NVIDIA could not analyse this photo. Try a different photo.")

    try:
        result = json.loads(choice.message.content)
    except (json.JSONDecodeError, TypeError):
        raise HTTPException(502, "NVIDIA gave a reply that could not be read. Please try again.")

    for key in RESULT_SCHEMA["required"]:
        if key not in result:
            raise HTTPException(502, "NVIDIA's reply was missing some information. Please try again.")

    if not result["face_found"]:
        raise HTTPException(400, "No clear face found. Use a photo of one face looking at the camera.")

    if result["skin_health_score"] < 0 or result["skin_health_score"] > 100:
        raise HTTPException(502, "NVIDIA gave an invalid score. Please try again.")

    return result