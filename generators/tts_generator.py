import os
import requests
from datetime import datetime
from config.settings import ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID, AUDIO_DIR


def generate_tts_elevenlabs(text: str, filename: str) -> str:
    """ElevenLabs TTS로 음성을 생성합니다."""
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}"
    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
    }
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
            "style": 0.3,
            "use_speaker_boost": True,
        },
    }

    response = requests.post(url, json=payload, headers=headers)
    response.raise_for_status()

    filepath = os.path.join(AUDIO_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(response.content)

    return filepath


def generate_all_audio(script_data: dict) -> dict:
    """원고의 모든 섹션 음성을 생성합니다."""
    print("[4/5] TTS 음성 생성 중...")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_dir = os.path.join(AUDIO_DIR, timestamp)
    os.makedirs(session_dir, exist_ok=True)

    audio_map = {}  # {section_name: filepath}
    full_script_parts = []

    sections = script_data.get("sections", [])

    for i, section in enumerate(sections, 1):
        section_name = section.get("name", f"section_{i}")
        script_text = section.get("script", "")

        if not script_text:
            continue

        filename = f"{i:02d}_{section_name}.mp3"
        full_path = os.path.join(session_dir, filename)
        print(f"  TTS 생성 중 ({i}/{len(sections)}): {section_name}")

        try:
            saved_path = generate_tts_elevenlabs(
                script_text, os.path.join(timestamp, filename)
            )
            audio_map[section_name] = saved_path
            full_script_parts.append(script_text)
        except Exception as e:
            print(f"  [경고] TTS 생성 실패 ({section_name}): {e}")

    print(f"  → 음성 파일 {len(audio_map)}개 생성 완료 ({session_dir})")
    return audio_map
