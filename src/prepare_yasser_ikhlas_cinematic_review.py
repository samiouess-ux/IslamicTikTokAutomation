#!/usr/bin/env python3
"""Prepare exact Yasser Al-Dosari Hafs ayah files for a cinematic review-only render."""
from __future__ import annotations
import json, os, re, subprocess
from pathlib import Path
from urllib.parse import urlparse
import requests
from requests.auth import HTTPBasicAuth

AUTH_URL = "https://oauth2.quran.foundation"
API_BASE = "https://apis.quran.foundation/content/api/v4"
CHAPTER, VERSES = 112, (1, 2, 3, 4)

def norm(v):
    return re.sub(r"[^a-z0-9]+", "", str(v).lower())

def name(v):
    if isinstance(v, dict):
        return str(v.get("name") or v.get("translated_name") or "")
    return str(v or "")

def api(session, method, url, **kwargs):
    r = session.request(method, url, timeout=(20, 90), **kwargs)
    if r.status_code in (401, 403, 429):
        raise RuntimeError(f"Quran Foundation API rejected request: HTTP {r.status_code}")
    r.raise_for_status()
    data = r.json()
    if not isinstance(data, dict):
        raise RuntimeError("Unexpected Quran Foundation API response.")
    return data

def main():
    cid, secret = os.getenv("QF_CLIENT_ID", "").strip(), os.getenv("QF_CLIENT_SECRET", "").strip()
    if not cid or not secret:
        raise RuntimeError("Missing QF_CLIENT_ID / QF_CLIENT_SECRET.")
    work = Path("build/yasser_ikhlas")
    audio_dir = Path("output/yasser_ikhlas_audio")
    work.mkdir(parents=True, exist_ok=True); audio_dir.mkdir(parents=True, exist_ok=True)
    full = work / "temporary_full_chapter.mp3"
    with requests.Session() as s:
        s.headers["User-Agent"] = "IslamicTikTokAutomation/1.0"
        token = api(s, "POST", f"{AUTH_URL}/oauth2/token",
                    auth=HTTPBasicAuth(cid, secret),
                    headers={"Content-Type":"application/x-www-form-urlencoded"},
                    data={"grant_type":"client_credentials","scope":"content.audio.read"}).get("access_token")
        if not token: raise RuntimeError("OAuth access token missing.")
        headers={"x-auth-token":token,"x-client-id":cid,"Accept":"application/json"}
        catalog=api(s,"GET",f"{API_BASE}/resources/chapter_reciters",params={"language":"en"},headers=headers)
        matches=[]
        for item in catalog.get("reciters",[]):
            n=norm(item.get("name","")); style=norm(name(item.get("style"))); qirat=norm(name(item.get("qirat")))
            if any(x in n for x in ("yasser","yasir","yaser")) and any(x in n for x in ("dosari","dawsari","dossari","dosary","dussary","dussari")) and "murattal" in style and "hafs" in qirat:
                matches.append(item)
        if len(matches)!=1 or not isinstance(matches[0].get("id"),int):
            raise RuntimeError(f"Expected exactly one Yasser Al-Dosari Murattal/Hafs catalog entry; found {len(matches)}.")
        reciter=matches[0]
        chapter=api(s,"GET",f"{API_BASE}/chapter_recitations/{reciter['id']}/{CHAPTER}",params={"segments":"true"},headers=headers)
        af=chapter.get("audio_file",{}); url=af.get("audio_url"); stamps=af.get("timestamps")
        if not isinstance(url,str) or urlparse(url).scheme!="https" or not isinstance(stamps,list):
            raise RuntimeError("Missing secure chapter audio URL or verse timestamps.")
        intervals=[]
        for verse in VERSES:
            found=[x for x in stamps if isinstance(x,dict) and x.get("verse_key")==f"{CHAPTER}:{verse}"]
            if len(found)!=1: raise RuntimeError(f"Expected one timestamp interval for {CHAPTER}:{verse}.")
            a,b=found[0].get("timestamp_from"),found[0].get("timestamp_to")
            if not isinstance(a,int) or not isinstance(b,int) or a<0 or b<=a: raise RuntimeError("Invalid ayah timestamp.")
            intervals.append((a/1000,b/1000))
        if any(intervals[i][0] < intervals[i-1][1] for i in range(1,len(intervals))):
            raise RuntimeError("Ayah timestamp intervals overlap or are out of order.")
        with s.get(url,stream=True,timeout=(20,150)) as response:
            response.raise_for_status()
            total=0
            with full.open("wb") as out:
                for chunk in response.iter_content(1024*1024):
                    if not chunk: continue
                    total+=len(chunk)
                    if total>250*1024*1024: raise RuntimeError("Full chapter exceeds safety limit.")
                    out.write(chunk)
    try:
        for verse,(start,end) in zip(VERSES,intervals):
            target=audio_dir/f"112_{verse:03d}.mp3"
            subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-i",str(full),
                "-af",f"atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS",
                "-c:a","libmp3lame","-q:a","2",str(target)],check=True)
            if not target.is_file() or target.stat().st_size<1024: raise RuntimeError(f"Missing extracted ayah {verse}.")
    finally:
        full.unlink(missing_ok=True)

    candidate={
      "candidate_id":"candidate_surah_al_ikhlas_112_1_4_yasser",
      "surah_number":112,
      "verses":[
        {"ayah":1,"arabic_uthmani":"قُلْ هُوَ ٱللَّهُ أَحَدٌ","english_saheeh_international":"Say, \"He is Allah , [who is] One,"},
        {"ayah":2,"arabic_uthmani":"ٱللَّهُ ٱلصَّمَدُ","english_saheeh_international":"Allah , the Eternal Refuge."},
        {"ayah":3,"arabic_uthmani":"لَمْ يَلِدْ وَلَمْ يُولَدْ","english_saheeh_international":"He neither begets nor is born,"},
        {"ayah":4,"arabic_uthmani":"وَلَمْ يَكُن لَّهُۥ كُفُوًا أَحَدٌۢ","english_saheeh_international":"Nor is there to Him any equivalent."}
      ]}
    Path("output/yasser_ikhlas_batch.json").write_text(json.dumps({
      "batch_status":"review_candidates_only","passages":[candidate]
    },ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    duration=round(sum(b-a for a,b in intervals),3)
    report={
      "rendering_allowed":False,"telegram_delivery":False,"auto_publish":False,
      "attribution":"Recitation: Yasser Al-Dosari | Audio: Quran Foundation",
      "items":[{
        "candidate_id":candidate["candidate_id"],"source_candidate_id":candidate["candidate_id"],
        "status":"audio_prepared_review_only","selected_reciter":"Yasser Al-Dosari",
        "part_index":1,"part_count":1,"requested_verses":[1,2,3,4],
        "selected_verses":[1,2,3,4],"duration_seconds":duration,
        "audio_file":str(audio_dir/"source.mp3"),
        "processed_audio_files":{str(v):str(audio_dir/f"112_{v:03d}.mp3") for v in VERSES}
      }]
    }
    Path("output/yasser_ikhlas_audio_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"reciter":reciter.get("name"),"style":name(reciter.get("style")),
      "qirat":name(reciter.get("qirat")),"ayah_intervals_seconds":intervals,
      "combined_duration_seconds":duration,"audio_files":4,"telegram_delivery":False,
      "auto_publish":False},ensure_ascii=False,indent=2))

if __name__=="__main__": main()
