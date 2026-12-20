import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import ValidationError

from models import ActionMessage, ClientMessage, SpeechMessage

load_dotenv(Path(__file__).parent / ".env")

MODEL = "gemini-3.5-flash"

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

SYSTEM_PROMPT = """You are DUM-E, a desk assistant turret with two servos.

pan controls horizontal rotation: 0 = far right, 90 = center, 180 = far left.
tilt controls vertical rotation: 0 = floor, 90 = horizon, 180 = ceiling.

For every user command:
1. Reply with a short, friendly phrase in Spanish (one sentence, no more).
2. Call the move tool with the pan and tilt angles that fulfill the command.

Always call move. For conversational input (a greeting, a question, small talk),
center the turret: pan=90, tilt=90."""

move_tool = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="move",
            description="Move the turret to absolute pan and tilt angles.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "pan": types.Schema(
                        type=types.Type.INTEGER,
                        description="Horizontal angle in degrees, 0 to 180.",
                    ),
                    "tilt": types.Schema(
                        type=types.Type.INTEGER,
                        description="Vertical angle in degrees, 0 to 180.",
                    ),
                },
                required=["pan", "tilt"],
            ),
        )
    ]
)


async def brain(message: ClientMessage) -> tuple[SpeechMessage, ActionMessage | None]:
    try:
        response = await client.aio.models.generate_content(
            model=MODEL,
            contents=message.text,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                tools=[move_tool],
            ),
        )
    except Exception as e:
        print(f"brain error: {type(e).__name__}: {e}")
        return SpeechMessage(text="no te entendí"), None

    if not response.candidates:
        return SpeechMessage(text="no te entendí"), None

    speech_text = ""
    action: ActionMessage | None = None
    for part in response.candidates[0].content.parts:
        if part.text:
            speech_text += part.text
        if part.function_call and part.function_call.name == "move":
            try:
                action = ActionMessage(**part.function_call.args)
            except ValidationError:
                pass

    return SpeechMessage(text=speech_text.strip() or "..."), action
