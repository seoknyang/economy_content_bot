import os
import time
import requests
from datetime import datetime
from config.settings import IMAGES_DIR, HF_API_KEY

HF_MODEL = "black-forest-labs/FLUX.1-schnell"
HF_URL = f"https://router.huggingface.co/hf-inference/models/{HF_MODEL}"


def generate_image(prompt: str, filepath: str) -> str:
    """HuggingFace FLUX.1-schnell으로 이미지를 생성하고 파일로 저장합니다."""
    headers = {"Authorization": f"Bearer {HF_API_KEY}"}
    payload = {
        "inputs": prompt,
        "parameters": {"width": 1280, "height": 720},
    }

    for attempt in range(5):
        response = requests.post(HF_URL, json=payload, headers=headers, timeout=120)

        # 모델 로딩 중 (503)
        if response.status_code == 503:
            try:
                estimated = response.json().get("estimated_time", 30)
            except Exception:
                estimated = 30
            wait = min(int(estimated) + 5, 60)
            print(f"  [모델 로딩 중] {wait}초 대기 후 재시도 ({attempt+1}/5)...")
            time.sleep(wait)
            continue

        # 요청 초과 (429)
        if response.status_code == 429:
            wait = 30 * (attempt + 1)
            print(f"  [Rate Limit] {wait}초 대기 후 재시도 ({attempt+1}/5)...")
            time.sleep(wait)
            continue

        response.raise_for_status()

        with open(filepath, "wb") as f:
            f.write(response.content)
        time.sleep(3)  # 다음 요청 전 짧은 대기
        return filepath

    raise RuntimeError(f"이미지 생성 실패 (5회 재시도 초과): {prompt[:50]}")


def generate_all_images(script_data: dict) -> dict:
    """원고의 모든 섹션에 대한 이미지를 생성합니다."""
    print("[3/5] 이미지 생성 중...")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_dir = os.path.join(IMAGES_DIR, timestamp)
    os.makedirs(session_dir, exist_ok=True)

    image_map = {}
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
                saved_path = generate_image(prompt, filepath)
                image_map[section_name].append(saved_path)
            except Exception as e:
                print(f"  [경고] 이미지 생성 실패: {e}")

    # 썸네일 생성
    thumbnail_concept = script_data.get("thumbnail_concept", "경제 뉴스 썸네일")
    print("  썸네일 생성 중...")
    try:
        thumbnail_path = generate_image(
            thumbnail_concept,
            os.path.join(session_dir, "thumbnail.png")
        )
        image_map["thumbnail"] = [thumbnail_path]
    except Exception as e:
        print(f"  [경고] 썸네일 생성 실패: {e}")

    print(f"  → 이미지 {count}장 생성 완료 ({session_dir})")
    return image_map
