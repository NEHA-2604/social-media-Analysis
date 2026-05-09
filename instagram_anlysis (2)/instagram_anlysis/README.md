# Content Analysis System

A beginner-friendly, modern interface that analyzes content from a link and produces:
- Sentiment analysis of comments (positive/neutral/negative)
- Engagement rate and an engagement score
- Top keywords extracted from comments/text
- Charts and export (CSV/PDF)

## Run the project

1. Open PowerShell in this folder:
   `c:\Users\Raj Singh\OneDrive\Documents\instagram_anlysis`

2. Create and activate a virtual environment (recommended):
   - Python 3.10+:
     - `python -m venv .venv`
     - `.venv\Scripts\Activate.ps1`

3. Install dependencies:
   - `pip install -r requirements.txt`

4. Start the UI:
   - `streamlit run main.py`

5. Paste a link and click `Analyze`.

## Optional real data (API keys)

### YouTube
Set an environment variable before running:
- `YOUTUBE_API_KEY=<your_key>`

### Instagram
Set both:
- `INSTAGRAM_ACCESS_TOKEN=<your_token>`
- `INSTAGRAM_MEDIA_ID=<media_id>`

If these are not provided, the app will automatically fall back to demo-safe data so the UI remains usable.

## Notes

- Scraping/real metrics for YouTube/Instagram usually require platform APIs and permissions.
- Website/Other mode uses best-effort HTML parsing and extracts text snippets as a "comments" proxy.

