"""
Direct instaloader test - fetch a known public reel.
This bypasses the analyzer to pinpoint exactly where any failure happens.
"""
import os, sys
sys.path.insert(0, '.')
from utils import load_env_file
from pathlib import Path
load_env_file(Path('.env'))

user = os.getenv('INSTAGRAM_USERNAME', '').strip()
pw   = os.getenv('INSTAGRAM_PASSWORD', '').strip()

import instaloader

L = instaloader.Instaloader(
    quiet=False,
    download_pictures=False,
    download_videos=False,
    download_video_thumbnails=False,
    download_geotags=False,
    download_comments=False,
    save_metadata=False,
    sleep=True,
    max_connection_attempts=3,
)

print(f"Logging in as: {user}")
try:
    L.login(user, pw)
    print("Login: SUCCESS\n")
except Exception as e:
    print(f"Login FAILED: {e}")
    sys.exit(1)

# Try a few different well-known shortcodes until one works
# These are real shortcodes from public accounts
test_shortcodes = [
    "C5p9gQBtMBB",  # a real public reel shortcode
    "C4z2qPHsVSr",  # another
    "C5QmFcLNGX1",  # another
]

for sc in test_shortcodes:
    print(f"Trying shortcode: {sc}")
    try:
        post = instaloader.Post.from_shortcode(L.context, sc)
        print(f"  owner      : @{post.owner_username}")
        print(f"  likes      : {post.likes}")
        print(f"  comments   : {post.comments}")
        print(f"  is_video   : {post.is_video}")
        if post.is_video:
            print(f"  views      : {post.video_view_count}")
        print("  SUCCESS - instaloader can fetch real data!\n")
        break
    except Exception as e:
        print(f"  FAILED: {e}\n")
