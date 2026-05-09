import os
import requests
from dotenv import load_dotenv

load_dotenv(".env")
access_token = os.getenv("INSTAGRAM_ACCESS_TOKEN")

print("Testing Instagram Basic Display API (graph.instagram.com)")
basic_url = f"https://graph.instagram.com/me?fields=id,username&access_token={access_token}"
r = requests.get(basic_url)
print(f"Status Code: {r.status_code}")
print(r.json())
