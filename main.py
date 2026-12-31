import os, asyncio, requests, subprocess, textwrap
import edge_tts
from google import genai
from PIL import Image, ImageDraw, ImageFont

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
prompt = """Ek Hindi motivational YouTube Shorts script likho, 70-90 shabdon me, Devanagari me.
Pehli line me bada hook ho jo sunne wale ko rok le. Sirf script likho, koi heading nahi.
Script ke baad nayi line me likho: SEARCH: aur uske aage 2-3 English shabd jo is topic ki video clip dhundne ke kaam aaye, jaise SEARCH: sunrise mountain"""
r = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
text = r.text.strip()
script = text
query = "success motivation"
if "SEARCH:" in text:
    script, query = text.rsplit("SEARCH:", 1)
    script = script.strip()
    query = query.strip().splitlines()[0].strip()
print(script)
print("CLIP SEARCH:", query)

for attempt, voice in enumerate(["hi-IN-MadhurNeural"]*3 + ["hi-IN-SwaraNeural"]):
    try:
        asyncio.run(edge_tts.Communicate(script, voice, rate="+5%").save("voice.mp3"))
        break
    except Exception as e:
        print("VOICE RETRY", attempt, e)
        import time; time.sleep(15)
dur = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0","voice.mp3"]).decode().strip())
print("DURATION:", dur)

key = os.environ["PIXABAY_KEY"]
hits = []
for q in [query, "success motivation", "sunrise nature"]:
    try:
        d = requests.get("https://pixabay.com/api/videos/", params={"key":key,"q":q,"per_page":20}, timeout=30).json()
        hits = d.get("hits", [])
    except Exception as e:
        print("pixabay error", e)
    if len(hits) >= 5:
        break
print("CLIPS FOUND:", len(hits))

clips = []
for h in hits:
    vids = h.get("videos", {})
    best = None
    for size in ["large","medium","small"]:
        v = vids.get(size)
        if v and v.get("url"):
            best = v
            break
    if best:
        clips.append(best["url"])
    if len(clips) >= 5:
        break

seg = dur / max(len(clips), 1) + 0.5
parts = []
for i, url in enumerate(clips):
    open(f"clip{i}.mp4","wb").write(requests.get(url, timeout=60).content)
    subprocess.run(["ffmpeg","-y","-i",f"clip{i}.mp4","-t",str(seg),"-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30","-an","-c:v","libx264","-preset","veryfast",f"part{i}.mp4"], check=True)
    parts.append(f"part{i}.mp4")

with open("list.txt","w") as f:
    for p in parts:
        f.write(f"file '{p}'\n")
subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i","list.txt","-c","copy","bg.mp4"], check=True)

open("font.ttf","wb").write(requests.get("https://github.com/google/fonts/raw/main/ofl/hind/Hind-Bold.ttf", timeout=30).content)
font = ImageFont.truetype("font.ttf", 64)
words = script.replace("\n"," ").split()
chunks = [" ".join(words[i:i+6]) for i in range(0, len(words), 6)]
step = dur / len(chunks)
for i, c in enumerate(chunks):
    img = Image.new("RGBA", (1080,1920), (0,0,0,0))
    dr = ImageDraw.Draw(img)
    lines = textwrap.wrap(c, width=18)
    y = 1920 - 260 - len(lines)*85
    dr.rounded_rectangle([60, y-30, 1020, y+len(lines)*85+20], radius=30, fill=(0,0,0,170))
    for ln in lines:
        w = dr.textlength(ln, font=font)
        dr.text(((1080-w)/2, y), ln, font=font, fill=(255,255,0,255))
        y += 85
    img.save(f"cap{i}.png")

cmd = ["ffmpeg","-y","-i","bg.mp4"]
for i in range(len(chunks)):
    cmd += ["-i", f"cap{i}.png"]
cmd += ["-i","voice.mp3"]
fc = ""
prev = "0:v"
for i in range(len(chunks)):
    out = f"v{i}"
    fc += f"[{prev}][{i+1}:v]overlay=0:0:enable='between(t,{i*step:.2f},{(i+1)*step:.2f})'[{out}];"
    prev = out
fc = fc.rstrip(";")
cmd += ["-filter_complex", fc, "-map", f"[{prev}]", "-map", f"{len(chunks)+1}:a",
        "-c:v","libx264","-preset","veryfast","-c:a","aac","-t",str(dur),"final.mp4"]
subprocess.run(cmd, check=True)
print("VIDEO READY")

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
creds = Credentials(token=None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
    client_id=os.environ["YOUTUBE_CLIENT_ID"], client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
    token_uri="https://oauth2.googleapis.com/token")
yt = build("youtube","v3",credentials=creds)
title = script.split("।")[0][:80] + " #shorts #motivation"
body = {"snippet":{"title":title,"description":script+" #shorts #motivation #hindi","categoryId":"22"},
        "status":{"privacyStatus":"public","selfDeclaredMadeForKids":False}}
req = yt.videos().insert(part="snippet,status", body=body,
    media_body=MediaFileUpload("final.mp4", chunksize=-1, resumable=True))
resp = None
while resp is None:
    status, resp = req.next_chunk()
print("UPLOADED:", resp["id"])
