import json
import os
import time
from datetime import datetime
from google import genai
from config.settings import GEMINI_API_KEY, SCRIPTS_DIR

_GEMINI_MODEL = "gemini-2.5-flash"
_GEMINI_CALL_INTERVAL = 5


def _generate(client, prompt: str) -> str:
    """Rate limit 대응 재시도 포함 Gemini 호출."""
    for attempt in range(5):
        try:
            response = client.models.generate_content(model=_GEMINI_MODEL, contents=prompt)
            time.sleep(_GEMINI_CALL_INTERVAL)
            return response.text
        except Exception as e:
            err = str(e)
            if "429" in err or "quota" in err.lower() or "rate limit" in err.lower() or "exhausted" in err.lower():
                wait = 60 * (attempt + 1)
                print(f"  [Rate Limit] {wait}초 대기 후 재시도 ({attempt+1}/5)...")
                time.sleep(wait)
            else:
                raise
    raise RuntimeError("Gemini API 재시도 횟수 초과")


def generate_script(videos: list[dict]) -> dict:
    """3단계 프롬프트로 유튜브 원고를 생성합니다."""
    print("[2/5] 원고 생성 중 (3단계 프로세스)...")

    client = genai.Client(api_key=GEMINI_API_KEY)

    # 영상 요약 정보 구성
    video_summaries = []
    for v in videos[:10]:
        summary = f"제목: {v['title']}\n채널: {v['channel']}\n조회수: {v['views']:,}\n"
        if v.get("transcript"):
            summary += f"내용 요약: {v['transcript'][:300]}\n"
        video_summaries.append(summary)
    videos_text = "\n---\n".join(video_summaries)

    # STEP 1: 소재 분석 (벤치마킹 → 3막 8장 구조화)
    print("  → STEP 1: 소재 분석 중...")
    step1_prompt = f"""당신은 15년 경력의 수석 경제 분석가이자, 복잡한 지표를 일반인이 이해하기 쉬운 비유로 풀어내는 유튜브 콘텐츠 기획 전문가입니다. 유튜브 시청 지속 시간을 최적화하는 콘텐츠를 기획하세요.

# 작업 목표
아래 제공된 유튜브 인기 영상 데이터를 바탕으로 시청자가 깊이 공감할 수 있는 고품격 경제 분석 원고로 재창조하고자 합니다.
기승전결 3막 8장으로 주요 내용을 정리해주세요.

[참고 영상 목록]
{videos_text}"""

    step1_result = _generate(client,step1_prompt)
    print("  → STEP 1 완료")

    # STEP 2: 뼈대 잡기 (도입부 + 3막 8장, 장당 400자)
    print("  → STEP 2: 뼈대 잡기 중...")
    step2_prompt = f"""# 작업 목표
아래 기획안을 바탕으로 3막 8장에 도입부를 추가하는 구조로 만들어주세요.
1장당 400자 내외로 작성해주세요.
중간중간 이음새는 사람들이 궁금증을 가질 수 있도록 해주세요.
도입부는 역설적인 표현이나 반어적 표현들을 통해서 후킹을 해주세요.

[기획안]
{step1_result}"""

    step2_result = _generate(client,step2_prompt)
    print("  → STEP 2 완료")

    # STEP 3: 본문 작성 (챕터별 개별 작성)
    section_names = ["도입부", "1막 1장", "1막 2장", "1막 3장", "2막 4장", "2막 5장", "2막 6장", "3막 7장", "3막 8장"]
    chapter_keys = ["도입부", "1장", "2장", "3장", "4장", "5장", "6장", "7장", "8장"]

    step3_guide = """# 필수 집필 가이드 (Tone & Manner)
1. **분량:** 공백 포함 한글 1,300~1,500자 내외.
2. **문체 스타일:**
   - 문장은 짧고 간결하게 끊어주세요.
   - 문장 종결 어미(~입니다, ~하죠, ~라는 겁니다) 사용
   - 비유의 구체화: 추상적인 개념 대신 메인 비유를 활용해 눈앞에 그려지듯 묘사하세요.
   - 냉철하지만 따뜻한 톤 유지
3. **몰입 장치:** 챕터 초반에 강력한 질문이나 숫자로 시작하세요.
4. **브릿지 멘트:** 챕터 끝에 다음 내용이 궁금해지는 연결 멘트를 넣으세요.
5. **출력형식:** 주제, 소제목, 시간, BGM 제외. 원고만 줄글로 작성.
6. **절대 금지:** "저는 ~년 경력의 ~전문가입니다" 같은 자기소개 문구 금지. 화자는 익명의 내레이터입니다."""

    full_scripts = []
    for key in chapter_keys:
        print(f"  → STEP 3 [{key}] 작성 중...")
        prompt = f"""# 작업 목표
아래 뼈대 구조를 참고하여 [{key}]의 상세 대본만 작성해 주세요.

{step3_guide}

[뼈대 구조]
{step2_result}"""
        result = _generate(client, prompt)
        full_scripts.append(result.strip())
    print("  → STEP 3 완료")

    # STEP 4: 이미지 프롬프트 생성 (챕터별 개별 생성)
    image_prompt_guide = """# 작업 목표
당신은 문장을 이미지 프롬프트로 바꾸는 것이 목표입니다.
해당 대사를 어떻게 하면 시청자에게 시각적으로 잘 전달할 수 있을지 고민하여 대답합니다.

# 작업 규칙
문장별 분석: 입력된 대본을 1~2문장 단위로 쪼개어 번호를 매깁니다.
대표스타일: 2D 졸라맨 애니메이션. 졸라맨은 하얀색 피부고 옷은 다양한 스타일
화풍의 일관성 (Style Factor): 모든 프롬프트에 다음 스타일 키워드를 기본적으로 포함하세요.
A flat vector-style cartoon

# 주의사항
이미지 제작금지: 이미지를 직접 만드는 것이 아닙니다. 프롬프트만 작성하세요.
이미지에 한국어 문구를 그려야 할 경우, 영문 프롬프트에 영어로 적지 않고 한국어로만 적어주세요.

# 출력형식
아래 형식으로 작성하세요:
{번호}
{문장}: 문장 내용
{영문}: 영문 프롬프트
{번역}: 프롬프트 한국어 번역본"""

    sections = []
    for name, key, script in zip(section_names, chapter_keys, full_scripts):
        print(f"  → STEP 4 [{key}] 이미지 프롬프트 생성 중...")
        prompt = f"""{image_prompt_guide}

[대본]
{script}"""
        raw_section = _generate(client, prompt).strip()

        image_prompts = []
        image_sentences = []
        current_sentence = ""
        for line in raw_section.splitlines():
            if "{문장}" in line or line.strip().startswith("문장:"):
                current_sentence = line.split(":", 1)[-1].strip()
            elif "{영문}" in line or line.strip().startswith("영문:"):
                prompt_text = line.split(":", 1)[-1].strip()
                if prompt_text:
                    image_prompts.append(prompt_text)
                    image_sentences.append(current_sentence)
                    current_sentence = ""

        sections.append({
            "name": name,
            "script": script,
            "image_prompts_raw": raw_section,
            "image_prompts": image_prompts,
            "image_sentences": image_sentences,
        })
    print("  → STEP 4 완료")

    # STEP 5: 썸네일 프롬프트 생성
    print("  → STEP 5: 썸네일 프롬프트 생성 중...")
    thumbnail_prompt = f"""이 경제 콘텐츠의 주제를 가장 강렬하게 표현하는 유튜브 썸네일 이미지를 위한 영문 이미지 생성 프롬프트를 작성하세요.

조건:
- 스타일: A flat vector-style cartoon, eye-catching, bold YouTube thumbnail
- 경제/금융 주제가 명확히 드러날 것
- 텍스트 없이 이미지만으로 표현
- 50단어 이내의 영문 프롬프트만 출력 (설명 없이)

[주제 요약]
{step1_result[:800]}"""
    thumbnail_concept = _generate(client, thumbnail_prompt).strip()
    print("  → STEP 5 완료")

    script_data = {
        "title": "",
        "step1_analysis": step1_result,
        "step2_outline": step2_result,
        "sections": sections,
        "thumbnail_concept": thumbnail_concept,
    }

    # 파일 저장
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs(SCRIPTS_DIR, exist_ok=True)
    filepath = os.path.join(SCRIPTS_DIR, f"script_{timestamp}.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(script_data, f, ensure_ascii=False, indent=2)

    print(f"  → 원고 저장 완료: {filepath}")
    return script_data
