import json

from google import genai
from google.genai import errors, types
from dotenv import load_dotenv
from fastapi import HTTPException

from services.ai_service import SYSTEM_PROMPT, RESULT_SCHEMA, TIMEOUT_SECONDS

load_dotenv()

client = genai.Client(http_options=types.HttpOptions(timeout=TIMEOUT_SECONDS * 1000))

MODEL = "gemini-3.6-flash"


def ask_ai(image_data):
    try:
        interaction = client.interactions.create(
            model=MODEL,
            system_instruction=SYSTEM_PROMPT,
            input=[
                {"type": "image", "data": image_data, "mime_type": "image/jpeg"},
                {"type": "text", "text": "Describe the visible skin concerns in this photo."},
            ],
            response_format={"type": "text", "mime_type": "application/json", "schema": RESULT_SCHEMA},
            store=False,
            timeout=TIMEOUT_SECONDS,
        )
    except errors.ContinuationInterruptedError:
        raise HTTPException(504, "Gemini took too long to answer. Try again in a minute.")
    except Exception as error:
        if "Timeout" in type(error).__name__:
            raise HTTPException(504, "Gemini took too long to answer. Try again in a minute.")
        raise HTTPException(502, "The Gemini service had a problem. Try again in a minute.")

    if interaction.status != "completed":
        raise HTTPException(502, "Gemini could not analyse this photo. Try a different photo.")

    try:
        result = json.loads(interaction.output_text)
    except (json.JSONDecodeError, TypeError):
        raise HTTPException(502, "Gemini gave a reply that could not be read. Please try again.")

    for key in RESULT_SCHEMA["required"]:
        if key not in result:
            raise HTTPException(502, "Gemini's reply was missing some information. Please try again.")

    if not result["face_found"]:
        raise HTTPException(400, "No clear face found. Use a photo of one face looking at the camera.")

    if result["skin_health_score"] < 0 or result["skin_health_score"] > 100:
        raise HTTPException(502, "Gemini gave an invalid score. Please try again.")

    return result