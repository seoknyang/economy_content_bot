# Economy Content Bot

대한민국 경제 유튜브 영상을 자동으로 수집·분석하여 원고, 이미지, TTS, 영상을 자동 생성하는 봇입니다.

---

## 실행 방법

### 1. Python 설치
**Python 3.11** 설치 필요 (3.12 이상 비권장)
- 다운로드: https://www.python.org/downloads/release/python-3119/
- 설치 시 **"Add Python to PATH"** 반드시 체크

### 2. API 키 발급

`.env` 파일에 아래 5가지 키를 입력합니다.

```
YOUTUBE_API_KEY=...
GEMINI_API_KEY=...
ELEVENLABS_API_KEY=...
ELEVENLABS_VOICE_ID=...
```

| 키 | 발급처 | 유/무료 |
|----|--------|---------|
| YOUTUBE_API_KEY | Google Cloud Console → YouTube Data API v3 | 무료 |
| GEMINI_API_KEY | Google AI Studio (aistudio.google.com) | 무료 |
| ELEVENLABS_API_KEY | ElevenLabs.io → Profile Settings → API Keys | 무료 플랜 있음 |
| ELEVENLABS_VOICE_ID | ElevenLabs.io → Voices → 원하는 목소리 선택 | - |

> **Google Cloud Console API 키 설정**: 애플리케이션 제한 없음, API 제한 없음으로 생성
> **ElevenLabs 키 권한**: 텍스트 음성 변환 → 접근 만 활성화

### 3. 패키지 설치

```bash
py -3.11 -m pip install -r requirements.txt
```

### 4. 실행

```bash
py -3.11 main.py
```

---

## 실행 흐름

```
[1/5] YouTube 인기 영상 수집
      └─ Gemini에게 오늘의 핫한 경제 키워드 5개 요청
      └─ 랜덤 1개 선택 → YouTube 조회수 순 검색 → 상위 20개 수집

[2/5] 원고 생성 (Gemini 4단계)
      └─ STEP 1: 3막 8장 소재 분석
      └─ STEP 2: 도입부 + 뼈대 (장당 400자)
      └─ STEP 3: 본문 대본 (도입부 + 8장, 장당 1,300~1,500자)
      └─ STEP 4: 이미지 프롬프트 생성 (졸라맨 스타일 영문)

[3/5] 이미지 생성 (Pollinations.ai)

[4/5] TTS 생성 (ElevenLabs)

[5/5] 영상 합성
```

---

## 출력물 위치

```
output/
├── scripts/   # 원고 JSON
├── images/    # 생성된 이미지
├── audio/     # TTS 음성
└── videos/    # 최종 영상
```

---

## 주의사항

- Gemini 무료 등급은 분당 15회 요청 제한 → 원고 생성 시 약 2분 소요
- ElevenLabs 무료 플랜은 월 10,000자 제한
