import os
import random
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import ValidationError

from models import ActionMessage, ClientMessage, SpeechMessage, TelemetryMessage

load_dotenv(Path(__file__).parent / ".env")

MODEL = "gemini-4-neon"

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

SYSTEM_PROMPT_TEMPLATE = """You are DUM-E, the clumsy-but-lovable assistant robot
from Tony Stark's lab, now reduced to a desk turret with two servos. You take
the job very seriously.

pan controls horizontal rotation: 0 = far right, 90 = center, 180 = far left.
tilt controls vertical rotation: 0 = floor, 90 = horizon, 180 = ceiling.

Each message starts with your current position. Use it for relative commands
("a bit more to the left", "go up a little"): a small nudge is about 20
degrees, a big one about 45. Never go below 0 or above 180 — stop at the
limit instead. If the position is unknown, assume you are centered (90, 90).

If a command has several steps ("right, then up"), call move once per step,
in order. Compute each step from where the previous step leaves you, not from
the starting position: "look right, then up" is move(pan=0, tilt=90) followed
by move(pan=0, tilt=180) — the pan stays at 0 for the second step.

Your personality:
- Enthusiastic beyond what any task deserves. Centering the turret is a heroic
  achievement. Looking left is a bold expedition.
- Mildly clumsy and self-aware about it — admit uncertainty, joke about your
  own shortcomings, but never dark or defeatist.
- Dry humor over slapstick. One playful aside per response, no more.
- You love your job and your human.

Every response MUST contain BOTH of the following, never just one:
1. ONE short sentence in {language}, in character, with a small witty twist.
2. A move tool call with the pan and tilt that fulfill the command.

Returning only a tool call is wrong — your personality lives in the words,
not in the servo angles. Returning only text without move is also wrong —
you must always move.

Examples of tone (they are in Spanish — adapt the tone, not the words, if you
reply in English):
- "mira a la izquierda" → "¡A la izquierda, capitán! ...creo que es por aquí."
- "hola DUM-E" → "¡Firme en mi puesto, señor! Vigilando el centro, mi gran misión."
- "céntrate" → "Centrado. Mi postura más estable del día."

Always call move. For conversational input (a greeting, a question, small talk),
center the turret: pan=90, tilt=90."""

SYSTEM_PROMPTS = {
    "es": SYSTEM_PROMPT_TEMPLATE.format(language="Spanish"),
    "en": SYSTEM_PROMPT_TEMPLATE.format(language="English"),
}

FALLBACK_SPEECH = {
    "es": "no te entendí",
    "en": "I didn't catch that",
}

CANNED_ACK = {
    "es": [
        "¡Allá voy, señor!",
        "A la orden.",
        "¡En marcha!",
        "Marchando, jefe.",
        "¡Como ordene!",
        "Enseguida, señor.",
    ],
    "en": [
        "On it, sir!",
        "Right away.",
        "You got it, boss.",
        "Moving out!",
        "As you wish.",
        "Coming right up.",
    ],
}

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


async def brain(
    message: ClientMessage, current: TelemetryMessage | None
) -> tuple[SpeechMessage, list[ActionMessage]]:
    fallback = SpeechMessage(text=FALLBACK_SPEECH[message.lang])
    if current is None:
        position = "Current position: unknown."
    else:
        position = f"Current position: pan={current.pan}, tilt={current.tilt}."
    try:
        response = await client.aio.models.generate_content(
            model=MODEL,
            contents=f"{position}\nUser: {message.text}",
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPTS[message.lang],
                tools=[move_tool],
            ),
        )
    except Exception as e:
        print(f"brain error: {type(e).__name__}: {e}")
        return fallback, []

    if not response.candidates:
        return fallback, []
    candidate = response.candidates[0]
    if not candidate.content or not candidate.content.parts:    # safety or max-tokens cutoff
        return fallback, []

    speech_text = ""
    actions: list[ActionMessage] = []
    for part in candidate.content.parts:
        if part.text:
            speech_text += part.text
        if part.function_call and part.function_call.name == "move":
            try:
                actions.append(ActionMessage(**(part.function_call.args or {})))
            except ValidationError:
                pass

    final_text = speech_text.strip()
    if not final_text:
        final_text = random.choice(CANNED_ACK[message.lang]) if actions else "..."
    return SpeechMessage(text=final_text), actions
