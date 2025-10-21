"""
HealthConnect AI - Rosie Voice Assistant (Twilio-Safe XML Version)
Author: Vignesh Thangellapally
"""

from fastapi import FastAPI, Request, Form
from fastapi.responses import PlainTextResponse
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather
from dotenv import load_dotenv
import os
import openai

# Load environment variables
load_dotenv()
app = FastAPI(title="HealthConnect AI - Rosie")

# --- Configuration ---
TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
OPENAI_KEY = os.getenv("OPENAI_API_KEY")

client = Client(TWILIO_SID, TWILIO_AUTH)
openai.api_key = OPENAI_KEY

# --- Conversation memory ---
memory = {}

# ✅ Use your live ngrok URL here
NGROK_URL = "https://kimberlie-overdefiant-preciously.ngrok-free.dev"


# --- 1️⃣ Start Call ---
@app.post("/call")
async def make_call(name: str = Form(...), phone: str = Form(...), reason: str = Form("")):
    """Initiate AI-powered outbound call."""
    call = client.calls.create(
        to=phone,
        from_=TWILIO_NUMBER,
        url=f"{NGROK_URL}/voice"
    )
    memory[call.sid] = [
        {"role": "system", "content": (
            "You are Rosie, a kind, helpful hospital receptionist. "
            "You handle patient appointment scheduling with empathy and clarity."
        )}
    ]
    return {"status": "initiated", "sid": call.sid}


# --- 2️⃣ Greeting ---
@app.post("/voice", response_class=PlainTextResponse)
async def voice_entry(request: Request):
    """Initial greeting when the call connects."""
    resp = VoiceResponse()
    gather = Gather(
        input="speech",
        action=f"{NGROK_URL}/process_speech",  # FULL URL required
        method="POST",
        speech_timeout="auto"
    )
    gather.say(
        "Hi, this is Rosie from HealthConnect AI. "
        "I'm here to help schedule your appointment. "
        "How are you doing today?",
        voice="Polly.Joanna",
        language="en-US"
    )
    resp.append(gather)
    resp.redirect(f"{NGROK_URL}/voice")
    return PlainTextResponse(str(resp).strip(), media_type="application/xml")


# --- 3️⃣ Conversation Processing ---
@app.post("/process_speech", response_class=PlainTextResponse)
async def process_speech(request: Request):
    """Handle user speech and respond conversationally."""
    form = await request.form()
    user_text = form.get("SpeechResult", "").strip()
    call_sid = form.get("CallSid", "default")

    print(f"🗣️ User said: {user_text}")

    # Ensure conversation exists
    if call_sid not in memory:
        memory[call_sid] = [
            {"role": "system", "content": (
                "You are Rosie, a friendly hospital receptionist AI. "
                "Keep your replies under 25 words, sound empathetic and natural."
            )}
        ]

    if not user_text:
        # Fallback if no speech detected
        vr = VoiceResponse()
        g = Gather(
            input="speech",
            action=f"{NGROK_URL}/process_speech",
            method="POST",
            speech_timeout="auto"
        )
        g.say("Sorry, I didn’t hear that. Could you repeat?", voice="Polly.Joanna")
        vr.append(g)
        return PlainTextResponse(str(vr).strip(), media_type="application/xml")

    # Add user input to conversation
    memory[call_sid].append({"role": "user", "content": user_text})

    # Generate AI reply
    try:
        completion = openai.chat.completions.create(
            model="gpt-4o-mini",
            messages=memory[call_sid]
        )
        reply = completion.choices[0].message.content.strip()
    except Exception as e:
        print("⚠️ OpenAI error:", e)
        reply = "Sorry, there was an issue understanding you."

    memory[call_sid].append({"role": "assistant", "content": reply})
    print(f"🤖 Rosie: {reply}")

    # Create TwiML response
    vr = VoiceResponse()
    g = Gather(
        input="speech",
        action=f"{NGROK_URL}/process_speech",
        method="POST",
        speech_timeout="auto"
    )
    g.say(reply, voice="Polly.Joanna", language="en-US")
    vr.append(g)
    vr.pause(length=1)
    return PlainTextResponse(str(vr).strip(), media_type="application/xml")
