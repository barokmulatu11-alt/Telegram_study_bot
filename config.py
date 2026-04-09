import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TELEGRAM_TOKEN")
DB_NAME = "studybot_v2.db"

API_KEYS = {
    "gemini": os.getenv("GEMINI_API_KEY"),
    "mistral": os.getenv("MISTRAL_API_KEY"),
    "groq": os.getenv("GROQ_API_KEY"),
    "openrouter": os.getenv("OPENROUTER_API_KEY")
}

# Put your numeric Telegram Chat ID here so you can receive feedback messages.
# You can get this by messaging @userinfobot OR logging it printed from your app.
ADMIN_ID = int(os.getenv("ADMIN_ID", "1116549110"))

# Create a folder in your personal Google Drive and share it with your Service Account email
# giving it "Editor" permissions. Then paste the folder ID here!
DRIVE_FOLDER_ID = os.getenv("DRIVE_FOLDER_ID")
