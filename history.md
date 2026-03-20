# 작업 히스토리

## 2026-03-19

### 1. API 교체
- **Anthropic API → Google Gemini API** 교체 (무료 전환)
  - 모델: `gemini-2.0-flash` (무료 등급, 분당 15회 요청)
- **OpenAI DALL-E → Pollinations.ai** 교체 (무료 전환)

### 2. Python 버전 이슈 해결
- Python 3.14.3 → **Python 3.11** 설치
  - 이유: pillow 등 주요 패키지가 3.14 미지원
  - 실행 명령어: `py -3.11 main.py`

### 3. YouTube 수집 로직 변경 (`collectors/youtube_collector.py`)
- 기존: settings.py에 고정된 키워드 목록으로 전체 검색
- 변경:
  1. Gemini에게 오늘 날짜 기준 핫한 경제 뉴스 주제 5개 요청
  2. 5개 중 랜덤으로 1개 선택
  3. 선택된 키워드로 YouTube 조회수 순 검색 → 상위 20개 수집

### 4. 원고 생성 로직 변경 (`generators/script_generator.py`)
- 기존: 단일 프롬프트로 원고 생성
- 변경: **4단계 프로세스**로 고품질 원고 생성

  | 단계 | 내용 |
  |------|------|
  | STEP 1 | 소재 분석 — 수집된 영상 데이터 기반 3막 8장 구조 기획 |
  | STEP 2 | 뼈대 잡기 — 도입부 추가, 장당 400자 후킹 구조 작성 |
  | STEP 3 | 본문 작성 — 도입부 + 8장, 장당 1,300~1,500자 대본 |
  | STEP 4 | 이미지 프롬프트 생성 — 졸라맨 스타일 영문 프롬프트 (장별) |

- 원고 스타일: 짧고 간결한 문장, 브릿지 멘트, 몰입형 도입부
- 이미지 스타일: 2D 졸라맨 애니메이션, flat vector-style cartoon

### 5. Rate Limit 대응 추가 (`generators/script_generator.py`)
- 매 Gemini 호출 후 5초 대기 (분당 12회 → 무료 한도 이하)
- 429 오류 시 최대 5회 자동 재시도 (대기: 1분 → 2분 → 3분 순)

### 6. Gemini RPD 초과 문제 해결 (`generators/script_generator.py`)
- 원인: 무료 등급 일일 요청 수(RPD=20) 초과 — 기존 구조에서 호출 수가 21회
- 해결: STEP3(9챕터 → 1회 통합 호출), STEP4(9챕터 → 1회 통합 호출)로 변경
- 결과: 총 API 호출 수 21회 → **5회**로 감소

### 7. 이미지↔자막 싱크 구현 (`generators/script_generator.py`, `video/video_producer.py`)
- STEP4 출력에서 `{문장}` 필드를 파싱하여 `image_sentences` 리스트 추출
- 각 이미지와 대응 한글 문장을 1:1 매핑
- 이미지 표시 시간 = 해당 문장 글자수 비율 × 전체 오디오 길이
- 문장이 25자 초과 시 자막만 분할 표시 (이미지는 유지)

### 8. 한글 자막 추가 (`video/video_producer.py`)
- MoviePy `TextClip`으로 자막 레이어 합성
- 자막 최대 25자, 초과 시 분할
- 폰트: `NanumGothic` (나눔고딕 설치 필요)
- 자막 위치: 하단 (height - 150px)

### 9. 이미지 해상도 수정 (`generators/image_generator.py`, `config/settings.py`)
- 기존: 1792×1024 (7:4 비율, 잘못된 설정)
- 변경: **1920×1080 (16:9)** — YouTube 롱폼 표준 해상도
