import os
from dotenv import load_dotenv

load_dotenv()

# API Keys
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID")
HF_API_KEY = os.getenv("HF_API_KEY")

# YouTube 수집 설정
YOUTUBE_SEARCH_KEYWORDS = ["경제", "주식", "부동산", "금리", "환율", "재테크", "투자"]
YOUTUBE_MAX_RESULTS = 20
YOUTUBE_DAYS_RANGE = 30  # 최근 30일
YOUTUBE_REGION = "KR"
YOUTUBE_LANGUAGE = "ko"

# 원고 설정
SCRIPT_TARGET_MINUTES = 12  # 목표 영상 길이(분)
SCRIPT_WORDS_PER_MINUTE = 150  # TTS 기준 분당 글자수(한국어)
SCRIPT_SECTIONS = ["인트로", "섹션1", "섹션2", "섹션3", "아웃트로"]

# 이미지 설정
IMAGE_SIZE = "1920x1080"  # 16:9 비율
IMAGE_STYLE = "photorealistic, news style, professional"
IMAGES_PER_SECTION = 8  # 섹션당 이미지 수

# 영상 설정
VIDEO_RESOLUTION = (1920, 1080)
VIDEO_FPS = 30
VIDEO_SECONDS_PER_IMAGE = 5  # 이미지당 표시 시간(초)

# 경로 설정
OUTPUT_DIR = "output"
SCRIPTS_DIR = f"{OUTPUT_DIR}/scripts"
IMAGES_DIR = f"{OUTPUT_DIR}/images"
AUDIO_DIR = f"{OUTPUT_DIR}/audio"
VIDEOS_DIR = f"{OUTPUT_DIR}/videos"
