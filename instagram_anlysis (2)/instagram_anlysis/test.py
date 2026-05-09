import yt_dlp
import json
import os
from dotenv import load_dotenv

load_dotenv(".env")

ydl_opts = {
    'quiet': True,
    'no_warnings': True,
    'skip_download': True,
    'username': os.getenv('INSTAGRAM_USERNAME'),
    'password': os.getenv('INSTAGRAM_PASSWORD'),
}

with yt_dlp.YoutubeDL(ydl_opts) as ydl:
    info = ydl.extract_info("https://www.instagram.com/reel/C7X2W01vtQc/", download=False)
    
    print("Keys available:")
    for k in info.keys():
        if "count" in k or "share" in k or "repost" in k:
            print(f"- {k}: {info[k]}")
    print("Full structure dumped to info.json")
    
    with open("info.json", "w") as f:
        json.dump(info, f, indent=2)

