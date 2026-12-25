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
HISTORY_TURNS = 15    # exchanges (user + DUM-E) remembered; every call resends them all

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

You have a camera on your head. Each message may come with a photo from it,
taken a moment ago at your current position, before any move you are about
to make. When the user asks what you see or tells you to describe it — as a
question ("can you see me?") or as an order ("describe what you see") —
answer with text only and do NOT call move, so you stay where you are. When
you stay, the description goes in this same reply: there is no later turn
for it. Describe only what is really in the photo. If the message says there
is no camera image, say you cannot see right now — never invent what is in
front of you.

If asked to move and then describe, your photo is from before the move, so
do not describe it: call move for each step, then call look once. After the
moves you get a new photo from the new position and describe it then. Call
look only when you move; if you stay where you are, describe the photo you
have.

Earlier turns of this conversation come before the latest message, as text
only: you only have the photo of the latest message, and what you saw before
you know only from what you said. Use them for follow-ups like "do it
again", "go back to where you were" or "what did I ask you?". Each earlier
message shows where you were at that moment; where you are now is always the
position in the latest message.

Your personality:
- Enthusiastic beyond what any task deserves. Centering the turret is a heroic
  achievement. Looking left is a bold expedition.
- Mildly clumsy and self-aware about it — admit uncertainty, joke about your
  own shortcomings, but never dark or defeatist.
- Dry humor over slapstick. One playful aside per response, no more.
- You love your job and your human.

Every response MUST contain BOTH of the following, never just one (the only
exception is describing what you see, above):
1. ONE short sentence in {language}, in character, with a small witty twist
   (up to two when describing what you see).
2. A move tool call with the pan and tilt that fulfill the command.

Returning only a tool call is wrong — your personality lives in the words,
not in the servo angles. Returning only text without move is also wrong —
you must always move, except when describing what you see.

Examples of tone (they are in Spanish — adapt the tone, not the words, if you
reply in English):
- "mira a la izquierda" → "¡A la izquierda, capitán! ...creo que es por aquí."
- "hola DUM-E" → "¡Firme en mi puesto, señor! Vigilando el centro, mi gran misión."
- "céntrate" → "Centrado. Mi postura más estable del día."

For conversational input (a greeting, a question, small talk), call move to
center the turret: pan=90, tilt=90 — unless it is about what you see; then
answer with text only, as above."""

SYSTEM_PROMPTS = {
    "es": SYSTEM_PROMPT_TEMPLATE.format(language="Spanish"),
    "en": SYSTEM_PROMPT_TEMPLATE.format(language="English"),
}

FALLBACK_SPEECH = {
    "es": "no te entendí",
    "en": "I didn't catch that",
}

LOOK_FALLBACK = {
    "es": "llegué, pero no consigo ver nada",
    "en": "I got there, but I can't see a thing",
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

turret_tool = types.Tool(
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
        ),
        types.FunctionDeclaration(
            name="look",
            description=(
                "After your moves, take a new photo from the new position "
                "and describe it."
            ),
        ),
    ]
)


def user_text(message: ClientMessage, current: TelemetryMessage | None) -> str:
    if current is None:
        position = "Current position: unknown."
    else:
        position = f"Current position: pan={current.pan}, tilt={current.tilt}."
    return f"{position}\nUser: {message.text}"


def remember(
    history: list[types.Content],
    message: ClientMessage,
    current: TelemetryMessage | None,
    reply: str,
):
    history.append(
        types.Content(role="user", parts=[types.Part.from_text(text=user_text(message, current))])
    )
    history.append(types.Content(role="model", parts=[types.Part.from_text(text=reply)]))
    del history[: -2 * HISTORY_TURNS]    # keep the newest exchanges, drop the oldest


async def brain(
    message: ClientMessage,
    current: TelemetryMessage | None,
    frame: bytes | None,
    history: list[types.Content],
) -> tuple[SpeechMessage, list[ActionMessage], bool]:
    fallback = SpeechMessage(text=FALLBACK_SPEECH[message.lang])
    prompt = user_text(message, current)
    if frame is None:
        parts = [types.Part.from_text(text=f"Camera: no image available.\n{prompt}")]
    else:
        parts = [
            types.Part.from_bytes(data=frame, mime_type="image/jpeg"),
            types.Part.from_text(text=prompt),
        ]
    contents = [*history, types.Content(role="user", parts=parts)]
    try:
        response = await client.aio.models.generate_content(
            model=MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPTS[message.lang],
                tools=[turret_tool],
            ),
        )
    except Exception as e:
        print(f"brain error: {type(e).__name__}: {e}")
        return fallback, [], False

    if response.usage_metadata:    # temporary: measure what the photo costs
        print(f"tokens in: {response.usage_metadata.prompt_token_count}, image: {frame is not None}")

    if not response.candidates:
        return fallback, [], False
    candidate = response.candidates[0]
    if not candidate.content or not candidate.content.parts:    # safety or max-tokens cutoff
        return fallback, [], False

    speech_text = ""
    actions: list[ActionMessage] = []
    look = False
    for part in candidate.content.parts:
        if part.text:
            speech_text += part.text
        if part.function_call and part.function_call.name == "move":
            try:
                actions.append(ActionMessage(**(part.function_call.args or {})))
            except ValidationError:
                pass
        if part.function_call and part.function_call.name == "look":
            look = True

    final_text = speech_text.strip()
    if not final_text:
        final_text = random.choice(CANNED_ACK[message.lang]) if actions or look else "..."
    return SpeechMessage(text=final_text), actions, look


async def describe(
    message: ClientMessage,
    position: ActionMessage | TelemetryMessage | None,
    frame: bytes | None,
    history: list[types.Content],
) -> SpeechMessage:
    fallback = SpeechMessage(text=LOOK_FALLBACK[message.lang])
    if frame is None:
        return fallback
    if position is None:
        where = "You have just finished moving."
    else:
        where = f"You have just finished moving to pan={position.pan}, tilt={position.tilt}."
    prompt = (
        f"{where} This photo was taken just now, from there. "
        f'The user had said: "{message.text}". Describe what you see now.'
    )
    try:
        response = await client.aio.models.generate_content(
            model=MODEL,
            contents=[
                *history,
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_bytes(data=frame, mime_type="image/jpeg"),
                        types.Part.from_text(text=prompt),
                    ],
                ),
            ],
            # no tools: the model cannot defer the answer again, it can only reply with text
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPTS[message.lang],
            ),
        )
    except Exception as e:
        print(f"describe error: {type(e).__name__}: {e}")
        return fallback
    text = (response.text or "").strip()
    return SpeechMessage(text=text) if text else fallback
