import random
import time
from datetime import datetime, timedelta, timezone
from googleapiclient.discovery import build
from youtube_transcript_api import YouTubeTranscriptApi
import google.generativeai as genai
from config.settings import (
    YOUTUBE_API_KEY, YOUTUBE_MAX_RESULTS,
    YOUTUBE_DAYS_RANGE, YOUTUBE_REGION, YOUTUBE_LANGUAGE,
    GEMINI_API_KEY
)

_GEMINI_MODEL = "gemini-2.5-flash"


def _gemini_generate(model, prompt: str) -> str:
    """Rate limit 대응 재시도 포함 Gemini 호출."""
    for attempt in range(5):
        try:
            response = model.generate_content(prompt)
            time.sleep(5)
            return response.text
        except Exception as e:
            err = str(e)
            if "429" in err or "quota" in err.lower() or "rate" in err.lower() or "exhausted" in err.lower():
                wait = 60 * (attempt + 1)
                print(f"  [Rate Limit] {wait}초 대기 후 재시도 ({attempt+1}/5)...")
                time.sleep(wait)
            else:
                raise
    raise RuntimeError("Gemini API 재시도 횟수 초과")


def get_hot_keywords() -> list[str]:
    """Gemini에게 오늘의 핫한 경제 뉴스 주제 5개를 요청합니다."""
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(_GEMINI_MODEL)
    today = datetime.now().strftime("%Y년 %m월 %d일")
    prompt = f"{today} 기준으로 대한민국에서 가장 핫한 경제뉴스 주제 5개를 알려줘. 각 주제는 유튜브 검색 키워드로 쓸 수 있게 짧게(10자 이내) 작성하고, 번호 없이 줄바꿈으로만 구분해서 출력해줘."
    text = _gemini_generate(model, prompt)
    keywords = [line.strip() for line in text.strip().splitlines() if line.strip()][:5]
    return keywords


def collect_popular_videos(keyword: str = None) -> list[dict]:
    """최근 N일간 경제 분야 인기 영상을 수집합니다."""
    youtube = build("youtube", "v3", developerKey=YOUTUBE_API_KEY)
    published_after = (
        datetime.now(timezone.utc) - timedelta(days=YOUTUBE_DAYS_RANGE)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    video_ids = set()

    response = youtube.search().list(
        part="snippet",
        q=keyword,
        type="video",
        order="viewCount",
        publishedAfter=published_after,
        regionCode=YOUTUBE_REGION,
        relevanceLanguage=YOUTUBE_LANGUAGE,
        maxResults=20,
    ).execute()

    for item in response.get("items", []):
        video_ids.add(item["id"]["videoId"])

    if not video_ids:
        return []

    # 상세 통계 조회
    details_response = youtube.videos().list(
        part="snippet,statistics",
        id=",".join(list(video_ids)[:50]),
    ).execute()

    videos = []
    for item in details_response.get("items", []):
        videos.append({
            "id": item["id"],
            "title": item["snippet"]["title"],
            "channel": item["snippet"]["channelTitle"],
            "description": item["snippet"]["description"][:500],
            "published_at": item["snippet"]["publishedAt"],
            "views": int(item["statistics"].get("viewCount", 0)),
            "likes": int(item["statistics"].get("likeCount", 0)),
            "url": f"https://youtube.com/watch?v={item['id']}",
        })

    # 조회수 내림차순 정렬 후 상위 N개 반환
    videos.sort(key=lambda x: x["views"], reverse=True)
    return videos[:YOUTUBE_MAX_RESULTS]


def get_transcript(video_id: str) -> str:
    """영상의 자막(트랜스크립트)을 추출합니다."""
    try:
        transcript_list = YouTubeTranscriptApi.get_transcript(
            video_id, languages=["ko", "en"]
        )
        return " ".join([t["text"] for t in transcript_list])
    except Exception:
        return ""


def collect_with_transcripts() -> list[dict]:
    """인기 영상 수집 + 트랜스크립트 추출을 함께 수행합니다."""
    print("[1/5] 오늘의 핫한 경제 키워드 수집 중...")
    keywords = get_hot_keywords()
    print(f"  → Gemini 추천 키워드: {keywords}")
    keyword = random.choice(keywords)
    print(f"  → 선택된 키워드: '{keyword}'")

    print("  유튜브 인기 영상 수집 중...")
    videos = collect_popular_videos(keyword=keyword)
    print(f"  → {len(videos)}개 영상 수집 완료")

    for i, video in enumerate(videos, 1):
        print(f"  트랜스크립트 추출 중 ({i}/{len(videos)}): {video['title'][:40]}")
        video["transcript"] = get_transcript(video["id"])

    return videos
