import asyncio
import os
from datetime import datetime
import edge_tts
from config.settings import AUDIO_DIR

EDGE_TTS_VOICE = "ko-KR-SunHiNeural"


async def _generate_tts_async(text: str, filepath: str) -> dict:
    """edge-tts로 음성 생성 및 WordBoundary 타임스탬프 수집."""
    words = []
    word_starts = []
    word_ends = []
    audio_chunks = []

    communicate = edge_tts.Communicate(text, EDGE_TTS_VOICE)
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.append(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            # offset, duration은 100ns 단위
            start_sec = chunk["offset"] / 10_000_000
            dur_sec = chunk["duration"] / 10_000_000
            words.append(chunk["text"])
            word_starts.append(start_sec)
            word_ends.append(start_sec + dur_sec)

    with open(filepath, "wb") as f:
        for chunk in audio_chunks:
            f.write(chunk)

    return {
        "words": words,
        "word_start_times_seconds": word_starts,
        "word_end_times_seconds": word_ends,
    }


def generate_tts(text: str, filepath: str) -> tuple[str, dict]:
    """edge-tts로 음성과 word-level alignment를 생성합니다."""
    alignment = asyncio.run(_generate_tts_async(text, filepath))
    return filepath, alignment


def generate_all_audio(script_data: dict) -> tuple[dict, dict]:
    """원고의 모든 섹션 음성과 alignment를 생성합니다.

    Returns:
        (audio_map, alignment_map)
        - audio_map: {section_name: audio_filepath}
        - alignment_map: {section_name: alignment_dict}
    """
    print("[4/5] TTS 음성 생성 중...")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_dir = os.path.join(AUDIO_DIR, timestamp)
    os.makedirs(session_dir, exist_ok=True)

    audio_map = {}
    alignment_map = {}

    sections = script_data.get("sections", [])

    for i, section in enumerate(sections, 1):
        section_name = section.get("name", f"section_{i}")
        script_text = section.get("script", "")

        if not script_text:
            continue

        filename = f"{i:02d}_{section_name}.mp3"
        filepath = os.path.join(session_dir, filename)
        print(f"  TTS 생성 중 ({i}/{len(sections)}): {section_name}")

        try:
            saved_path, alignment = generate_tts(script_text, filepath)
            audio_map[section_name] = saved_path
            alignment_map[section_name] = alignment
        except Exception as e:
            print(f"  [경고] TTS 생성 실패 ({section_name}): {e}")

    print(f"  → 음성 파일 {len(audio_map)}개 생성 완료 ({session_dir})")
    return audio_map, alignment_map
