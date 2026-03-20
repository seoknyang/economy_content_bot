import json
import os
import time
from datetime import datetime
import google.generativeai as genai
from config.settings import GEMINI_API_KEY, SCRIPTS_DIR

_GEMINI_CALL_INTERVAL = 5  # 초 (무료 등급: 분당 15회 → 4초 간격이면 안전)


def _generate(model, prompt: str) -> str:
    """Rate limit 대응 재시도 포함 Gemini 호출."""
    for attempt in range(5):
        try:
            response = model.generate_content(prompt)
            time.sleep(_GEMINI_CALL_INTERVAL)
            return response.text
        except Exception as e:
            err = str(e)
            if "429" in err or "quota" in err.lower() or "rate" in err.lower():
                wait = 60 * (attempt + 1)
                print(f"  [Rate Limit] {wait}초 대기 후 재시도 ({attempt+1}/5)...")
                time.sleep(wait)
            else:
                raise
    raise RuntimeError("Gemini API 재시도 횟수 초과")


def generate_script(videos: list[dict]) -> dict:
    """3단계 프롬프트로 유튜브 원고를 생성합니다."""
    print("[2/5] 원고 생성 중 (3단계 프로세스)...")

    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel("gemini-2.5-flash")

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

    step1_result = _generate(model, step1_prompt)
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

    step2_result = _generate(model, step2_prompt)
    print("  → STEP 2 완료")

    # STEP 3: 본문 작성 (도입부 + 8장 전체를 한 번에)
    print("  → STEP 3: 본문 작성 중 (전체 한 번에)...")
    step3_prompt = f"""# 작업 목표
도입부와 1장~8장, 총 9개 챕터의 상세 대본을 순서대로 모두 작성해 주세요.

# 필수 집필 가이드 (Tone & Manner)
1. **분량:** 각 챕터당 공백 포함 한글 1,300~1,500자 내외.
2. **문체 스타일:**
   - 문장은 짧고 간결하게 끊어주세요.
   - 문장 종결 어미(~입니다, ~하죠, ~라는 겁니다) 사용
   - 비유의 구체화: 추상적인 개념 대신 메인 비유를 활용해 눈앞에 그려지듯 묘사하세요.
   - 냉철하지만 따뜻한 톤 유지
3. **몰입 장치:** 각 챕터 초반에 강력한 질문이나 숫자로 시작하세요.
4. **브릿지 멘트:** 각 챕터 끝에 다음 내용이 궁금해지는 연결 멘트를 넣으세요.
5. **출력형식:** 주제, 소제목, 시간, BGM 제외. 원고만 줄글로 작성.
6. **절대 금지:** "저는 ~년 경력의 ~전문가입니다" 같은 자기소개 문구 금지. 화자는 익명의 내레이터입니다.

# 출력 구분 형식
각 챕터는 반드시 아래 구분자로 시작해주세요:
[도입부]
(도입부 원고)

[1장]
(1장 원고)

...

[8장]
(8장 원고)

[뼈대 구조]
{step2_result}"""

    step3_result = _generate(model, step3_prompt)
    print("  → STEP 3 완료")

    # 챕터별 분리
    section_names = ["도입부", "1막 1장", "1막 2장", "1막 3장", "2막 4장", "2막 5장", "2막 6장", "3막 7장", "3막 8장"]
    chapter_keys = ["도입부", "1장", "2장", "3장", "4장", "5장", "6장", "7장", "8장"]
    full_scripts = []
    for i, key in enumerate(chapter_keys):
        start_marker = f"[{key}]"
        next_marker = f"[{chapter_keys[i+1]}]" if i + 1 < len(chapter_keys) else None
        if start_marker in step3_result:
            start = step3_result.index(start_marker) + len(start_marker)
            end = step3_result.index(next_marker) if next_marker and next_marker in step3_result else len(step3_result)
            full_scripts.append(step3_result[start:end].strip())
        else:
            full_scripts.append("")

    # STEP 4: 이미지 프롬프트 생성 (전체 한 번에)
    print("  → STEP 4: 이미지 프롬프트 생성 중 (전체 한 번에)...")
    full_script_text = "\n\n".join(
        f"[{key}]\n{script}" for key, script in zip(chapter_keys, full_scripts)
    )
    image_prompt_request = f"""# 작업 목표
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
각 챕터는 [도입부], [1장] ... [8장] 구분자로 나눠서 출력하고,
챕터 내에서는 아래 형식으로 작성하세요:
{{번호}}
{{문장}}: 문장 내용
{{영문}}: 영문 프롬프트
{{번역}}: 프롬프트 한국어 번역본

[전체 대본]
{full_script_text}"""

    raw_all_image_prompts = _generate(model, image_prompt_request).strip()
    print("  → STEP 4 완료")

    # 챕터별 이미지 프롬프트 분리
    sections = []
    for i, (name, key, script) in enumerate(zip(section_names, chapter_keys, full_scripts)):
        start_marker = f"[{key}]"
        next_key = chapter_keys[i+1] if i + 1 < len(chapter_keys) else None
        next_marker = f"[{next_key}]" if next_key else None

        if start_marker in raw_all_image_prompts:
            start = raw_all_image_prompts.index(start_marker) + len(start_marker)
            end = raw_all_image_prompts.index(next_marker) if next_marker and next_marker in raw_all_image_prompts else len(raw_all_image_prompts)
            raw_section = raw_all_image_prompts[start:end].strip()
        else:
            raw_section = ""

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
            "image_sentences": image_sentences,  # 이미지별 대응 문장
        })

    script_data = {
        "title": "",
        "step1_analysis": step1_result,
        "step2_outline": step2_result,
        "sections": sections,
    }

    # 파일 저장
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs(SCRIPTS_DIR, exist_ok=True)
    filepath = os.path.join(SCRIPTS_DIR, f"script_{timestamp}.json")
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(script_data, f, ensure_ascii=False, indent=2)

    print(f"  → 원고 저장 완료: {filepath}")
    return script_data
