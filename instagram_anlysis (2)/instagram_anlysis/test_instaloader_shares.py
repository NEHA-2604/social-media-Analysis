import __main__
import instaloader
import os
from dotenv import load_dotenv

load_dotenv(".env")
user = os.getenv("INSTAGRAM_USERNAME")
pw = os.getenv("INSTAGRAM_PASSWORD")

L = instaloader.Instaloader(quiet=True)
try:
    L.login(user, pw)
except Exception as e:
    print(f"Login failed: {e}")

try:
    post = instaloader.Post.from_shortcode(L.context, "C5p9gQBtMBB")
    print("Post fetched successfully.")
    
    # Try finding something share-related
    print("Likes:", post.likes)
    print("Comments:", post.comments)
    print("Views:", getattr(post, 'video_view_count', 'N/A'))
    print("Reshares:", getattr(post, 'reshares', getattr(post, 'shares', 'Not available')))
    
    # Dump the raw json
    import json
    with open("instaloader_raw.json", "w") as f:
        json.dump(post._node, f, indent=2)
    print("Dumped raw to instaloader_raw.json")
except Exception as e:
    print(f"Error fetching: {e}")
