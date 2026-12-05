
PROMPT_VERSION = 1
TIMEOUT_SECONDS = 60

SEVERITY_LEVELS = ["none", "mild", "moderate", "severe"]

SYSTEM_PROMPT = """You look at one photo of a person's face and describe visible skin concerns.
This is for general information only. It is not a medical diagnosis.

Rate each of these four concerns: acne, hyperpigmentation, dark circles and skin texture.
For each one, choose exactly one severity: none, mild, moderate or severe.

Give a skin health score from 0 to 100, where 100 means no visible concerns.

Write a short summary of 2 to 3 sentences for the user. Use the words "signs consistent with".
Never name a disease, never diagnose, and never recommend products or medicines.

If the photo does not show exactly one clear human face, set face_found to false."""

RESULT_SCHEMA = {
    "type": "object",
    "properties": {
        "face_found": {"type": "boolean"},
        "acne": {"type": "string", "enum": SEVERITY_LEVELS},
        "hyperpigmentation": {"type": "string", "enum": SEVERITY_LEVELS},
        "dark_circles": {"type": "string", "enum": SEVERITY_LEVELS},
        "texture": {"type": "string", "enum": SEVERITY_LEVELS},
        "skin_health_score": {"type": "integer"},
        "summary": {"type": "string"},
    },
    "required": ["face_found", "acne", "hyperpigmentation", "dark_circles",
                 "texture", "skin_health_score", "summary"],
    "additionalProperties": False,
}


