"""
HealthConnect AI - Conversational AI Voice Assistant
Author: Vignesh Thangellapally
"""

from fastapi import FastAPI, Request, Form
from fastapi.responses import PlainTextResponse
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather
from dotenv import load_dotenv
import os
import openai

load_dotenv()
app = FastAPI(title="HealthConnect AI - Voice Assistant")

# --- Twilio & OpenAI Configuration ---
TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
OPENAI_KEY = os.getenv("OPENAI_API_KEY")

client = Client(TWILIO_SID, TWILIO_AUTH)
openai.api_key = OPENAI_KEY


# --- Step 1: Trigger a Call ---
@app.post("/call")
async def make_call(name: str = Form(...), phone: str = Form(...), reason: str = Form("")):
    """Start an AI-powered outbound call."""
    call = client.calls.create(
        to=phone,
        from_=TWILIO_NUMBER,
        url="https://YOUR-NGROK-ID.ngrok.io/voice"
    )
    return {"status": "initiated", "sid": call.sid}


# --- Step 2: Greet and Ask First Question ---
@app.post("/voice", response_class=PlainTextResponse)
async def voice_webhook(request: Request):
    """Twilio starts here when the call connects."""
    form = await request.form()
    reason = form.get("reason", "an appointment")

    resp = VoiceResponse()
    gather = Gather(
        input="speech",
        action="/process_speech",
        speech_timeout="auto",
        method="POST"
    )
    gather.say(
        f"Hello! This is HealthConnect AI. I’m calling to help you with {reason}. "
        "Can you please tell me your preferred day and time for the appointment?"
    )
    resp.append(gather)
    resp.redirect("/voice")
    return PlainTextResponse(str(resp), media_type="application/xml")


# --- Step 3: Process AI Conversation ---
@app.post("/process_speech", response_class=PlainTextResponse)
async def process_speech(request: Request):
    """Handle user's speech and respond conversationally using OpenAI."""
    form = await request.form()
    user_speech = form.get("SpeechResult", "")

    print(f"User said: {user_speech}")

    # --- Send user's speech to OpenAI ---
    completion = openai.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a friendly AI voice receptionist for a hospital. Keep answers short and spoken naturally."},
            {"role": "user", "content": user_speech}
        ]
    )

    ai_reply = completion.choices[0].message.content.strip()
    print(f"AI Reply: {ai_reply}")

    # --- Create TwiML to respond with voice ---
    response = VoiceResponse()
    gather = Gather(
        input="speech",
        action="/process_speech",
        speech_timeout="auto",
        method="POST"
    )
    gather.say(ai_reply)
    response.append(gather)

    # Continue conversation
    return PlainTextResponse(str(response), media_type="application/xml")
