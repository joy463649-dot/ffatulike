import os

# Telegram Bot Token
BOT_TOKEN = os.getenv("BOT_TOKEN", "9249984936:AAFLOe1-b3I0SqyW28mU1c48mgVPtaQNiwo")

# তোমার API Credentials (ইউজারদের কাছে দেখা যাবে না)
API_ENDPOINT = "https://proapis.hlgamingofficial.com/main/games/freefire/likes/api"
USER_UID = "R59ueb3cGIdvR6eOWjOYhgZZDey1"
API_KEY = "p1GI9ba4Z9A09Y4HkuQ7k3sT4ldaww"

# সাপোর্টেড রিজিয়ন ও লাইক অপশন (1 থেকে 5)
REGIONS = ["BD", "IND", "PK", "SG", "ME", "BR"]
DEFAULT_REGION = "PK"

LIKE_CHOICES = {
    "1": 10,
    "2": 20,
    "3": 30,
    "4": 50,
    "5": 100,
}

HISTORY_FILE = "history.json"
