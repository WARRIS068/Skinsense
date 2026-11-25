import json

from google import genai
from dotenv import load_dotenv
from fastapi import HTTPException

from services.ai_service import SYSTEM_PROMPT, RESULT_SCHEMA

load_dotenv()

client = genai.Client()

MODEL = "gemini-3.6-flash"
PROMPT_VERSION = 1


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
        )
    except Exception:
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