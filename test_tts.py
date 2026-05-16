import os
from dotenv import load_dotenv
load_dotenv()
from oum.clients.elevenlabs import generate_narration_audio
path = generate_narration_audio("Hello, this is a test of the ElevenLabs integration.", "test_integration.mp3")
print("Audio saved to:", path)
