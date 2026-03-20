import json
import os
import time
import requests
from datetime import datetime
from urllib.parse import quote
from config.settings import IMAGE_STYLE, IMAGES_DIR


def generate_image(prompt: str, filename: str) -> str:
    """Pollinations.ai로 이미지를 생성하고 파일로 저장합니다."""
    full_prompt = f"{prompt}, {IMAGE_STYLE}, 4K, no text overlay"
    encoded_prompt = quote(full_prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1920&height=1080&nologo=true"

    for attempt in range(5):
        response = requests.get(url, timeout=120)
        content_type = response.headers.get("Content-Type", "")

        # JSON 오류 응답 감지 (Queue full 등)
        if "application/json" in content_type or response.content[:1] == b"{":
            try:
                err = response.json()
                wait = 15 * (attempt + 1)
                print(f"  [Queue Full] {wait}초 대기 후 재시도 ({attempt+1}/5)...")
                time.sleep(wait)
                continue
            except Exception:
                pass

        filepath = os.path.join(IMAGES_DIR, filename)
        with open(filepath, "wb") as f:
            f.write(response.content)
        time.sleep(8)  # 다음 요청 전 대기
        return filepath

    raise RuntimeError(f"이미지 생성 실패 (5회 재시도 초과): {prompt[:50]}")


def generate_all_images(script_data: dict) -> dict:
    """원고의 모든 섹션에 대한 이미지를 생성합니다."""
    print("[3/5] 이미지 생성 중...")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_dir = os.path.join(IMAGES_DIR, timestamp)
    os.makedirs(session_dir, exist_ok=True)

    image_map = {}  # {section_name: [filepath, ...]}

    sections = script_data.get("sections", [])
    total_prompts = sum(len(s.get("image_prompts", [])) for s in sections)
    count = 0

    for section in sections:
        section_name = section.get("name", "unknown")
        prompts = section.get("image_prompts", [])
        image_map[section_name] = []

        for i, prompt in enumerate(prompts):
            count += 1
            filename = f"{section_name}_{i+1}.png"
            filepath = os.path.join(session_dir, filename)
            print(f"  이미지 생성 중 ({count}/{total_prompts}): {prompt[:50]}...")

            try:
                saved_path = generate_image(prompt, os.path.join(timestamp, filename))
                image_map[section_name].append(saved_path)
            except Exception as e:
                print(f"  [경고] 이미지 생성 실패: {e}")

    # 썸네일 생성
    thumbnail_concept = script_data.get("thumbnail_concept", "경제 뉴스 썸네일")
    print(f"  썸네일 생성 중...")
    try:
        thumbnail_path = generate_image(
            thumbnail_concept,
            os.path.join(timestamp, "thumbnail.png")
        )
        image_map["thumbnail"] = [thumbnail_path]
    except Exception as e:
        print(f"  [경고] 썸네일 생성 실패: {e}")

    print(f"  → 이미지 {count}장 생성 완료 ({session_dir})")
    return image_map
