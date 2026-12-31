import os, random, subprocess, asyncio, textwrap, requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

topic = "koi ek viral topic jo YouTube Shorts par zyada views aur comments laaye, har baar bilkul naya"
prompt = "Hindi me 120 shabdon ki viral YouTube Shorts script likho. Pehle khud ek naya trending topic chuno jo zyada views aur comments laaye, har baar pichle se bilkul alag. Pehli line me aisa hook ho jo 2 second me roke. Aakhir me ek sawal puchho jiska jawab log comment me dein. Sirf script likho, title ya hashtag nahi."
r = requests.post(
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
    headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
    json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=60)
print(r.text); script = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
print(topic); print(script)

async def speak():
    await edge_tts.Communicate(script, "hi-IN-MadhurNeural").save("voice.mp3")
asyncio.run(speak())
print("A1 Awaaz ban gayi")

img = Image.new("RGB", (1080, 1920), (20, 20, 60))
d = ImageDraw.Draw(img)
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 64)
except:
    font = ImageFont.load_default()
y = 700
for line in textwrap.wrap (script[:90],18):
    d.text((540, y), line, font=font, fill="white", anchor="mm"); y += 90
img.save("bg.jpg")
print("A2 Photo ban gayi")

subprocess.run(["ffmpeg","-y","-loop","1","-i","bg.jpg","-i","voice.mp3",
    "-c:v","libx264","-tune","stillimage","-c:a","aac","-b:a","192k",

    "-pix_fmt","yuv420p","-shortest","video.mp4"], check=True)
print("A3 Video ban gaya")
print("A4 Upload shuru", flush=True)
creds = Credentials(None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token",
    client_id=os.environ["YOUTUBE_CLIENT_ID"],
    client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
yt = build("youtube", "v3", credentials=creds)
yt.videos().insert(part="snippet,status", body={
    "snippet": {"title": script[:60]+ " #shorts", "description": script + "\n#shorts #motivation #hindi",
                "categoryId": "22"},
    "status": {"privacyStatus": "public"}},
    media_body=MediaFileUpload("video.mp4", resumable=True)).execute()
print("UPLOAD HO GAYA")
