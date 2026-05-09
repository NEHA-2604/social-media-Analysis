import os
import requests
import json
from dotenv import load_dotenv

load_dotenv(".env")
access_token = os.getenv("INSTAGRAM_ACCESS_TOKEN")
media_id = os.getenv("INSTAGRAM_MEDIA_ID") 

insights_url = (
    f"https://graph.facebook.com/v22.0/{media_id}/insights"
    f"?metric=plays,reach,video_views,shares"
    f"&access_token={access_token}"
)

r = requests.get(insights_url)
print(r.status_code)

with open("graph_out.json", "w", encoding="utf-8") as f:
    json.dump(r.json(), f, indent=2)
