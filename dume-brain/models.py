from pydantic import BaseModel, Field


class ClientMessage(BaseModel):
    text: str


class SpeechMessage(BaseModel):
    text: str


class ActionMessage(BaseModel):
    pan: int = Field(ge=0, le=180)
    tilt: int = Field(ge=0, le=180)


class TelemetryMessage(BaseModel):
    pan: int = Field(ge=0, le=180)
    tilt: int = Field(ge=0, le=180)
