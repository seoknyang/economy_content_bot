import os
import re
from datetime import datetime
from moviepy import (
    ImageClip, AudioFileClip, TextClip, CompositeVideoClip,
    concatenate_videoclips
)
from config.settings import VIDEO_RESOLUTION, VIDEO_FPS, VIDEOS_DIR


MAX_SUBTITLE_CHARS = 25


def _split_sentences(text: str) -> list[str]:
    """문장 단위로 분리 후 25자 초과 시 추가 분할합니다."""
    sentences = re.split(r'(?<=[.!?])\s+|(?<=다)\s+|(?<=요)\s+|(?<=죠)\s+', text.strip())
    result = []
    for s in sentences:
        s = s.strip()
        if not s:
            continue
        while len(s) > MAX_SUBTITLE_CHARS:
            # 25자 이내에서 자연스러운 끊김 지점(쉼표, 조사 등) 탐색
            cut = s[:MAX_SUBTITLE_CHARS].rfind(' ')
            if cut <= 0:
                cut = MAX_SUBTITLE_CHARS
            result.append(s[:cut].strip())
            s = s[cut:].strip()
        if s:
            result.append(s)
    return result


def _make_subtitle_clip(text: str, duration: float, start: float, width: int, height: int):
    """단일 자막 클립 생성."""
    try:
        return (
            TextClip(
                text=text,
                font_size=36,
                color="white",
                stroke_color="black",
                stroke_width=2,
                font="NanumGothic",
                size=(width - 80, None),
                method="caption",
                duration=duration,
            )
            .with_position(("center", height - 150))
            .with_start(start)
        )
    except Exception:
        return None


def create_section_clip(images: list[str], audio_path: str, section_name: str,
                        script_text: str = "", image_sentences: list[str] = None):
    """이미지↔문장 1:1 매칭으로 이미지와 자막을 싱크 맞춰 합성합니다."""
    if not os.path.exists(audio_path):
        return None

    audio = AudioFileClip(audio_path)
    audio_duration = audio.duration
    w, h = VIDEO_RESOLUTION

    valid_images = [p for p in (images or []) if os.path.exists(p)]

    # image_sentences: 이미지별 대응 문장 (script_generator에서 추출)
    # 없으면 script_text를 분할해서 균등 배분
    if image_sentences and valid_images and len(image_sentences) == len(valid_images):
        pairs = list(zip(valid_images, image_sentences))
    elif valid_images and script_text:
        sentences = _split_sentences(script_text)
        n = len(valid_images)
        # 문장을 이미지 수만큼 그룹으로 묶어서 각 이미지에 대표 문장 배정
        groups = [""] * n
        for idx, s in enumerate(sentences):
            groups[min(idx * n // len(sentences), n - 1)] += s + " "
        pairs = [(img, g.strip()) for img, g in zip(valid_images, groups)]
    elif valid_images:
        pairs = [(img, "") for img in valid_images]
    else:
        pairs = []

    if not pairs:
        from moviepy import ColorClip
        base = ColorClip(size=VIDEO_RESOLUTION, color=(0, 0, 0), duration=audio_duration)
        return base.with_audio(audio)

    # 각 이미지의 표시 시간 = 대응 문장 글자수 비율
    total_chars = sum(len(sentence) for _, sentence in pairs) or len(pairs)
    image_clips = []
    subtitle_clips = []
    current_time = 0.0

    for img_path, sentence in pairs:
        char_count = len(sentence) if sentence else 1
        img_dur = audio_duration * (char_count / total_chars)

        image_clips.append(
            ImageClip(img_path).resized(VIDEO_RESOLUTION).with_duration(img_dur)
        )

        # 문장을 25자 단위로 분할해 이미지 구간 안에 배분
        sub_sentences = _split_sentences(sentence) if sentence else []
        if sub_sentences:
            sub_total = sum(len(s) for s in sub_sentences) or 1
            sub_time = current_time
            for s in sub_sentences:
                sub_dur = img_dur * (len(s) / sub_total)
                clip = _make_subtitle_clip(s, sub_dur, sub_time, w, h)
                if clip:
                    subtitle_clips.append(clip)
                sub_time += sub_dur

        current_time += img_dur

    base = concatenate_videoclips(image_clips)
    layers = [base] + subtitle_clips
    return CompositeVideoClip(layers).with_audio(audio)


def produce_video(script_data: dict, image_map: dict, audio_map: dict) -> str:
    """모든 섹션을 합쳐 최종 영상을 만듭니다."""
    print("[5/5] 영상 합성 중...")

    os.makedirs(VIDEOS_DIR, exist_ok=True)
    sections = script_data.get("sections", [])
    clips = []

    for section in sections:
        section_name = section.get("name", "")
        images = image_map.get(section_name, [])
        audio_path = audio_map.get(section_name, "")

        if not audio_path:
            print(f"  [스킵] 오디오 없음: {section_name}")
            continue

        print(f"  클립 생성 중: {section_name}")
        script_text = section.get("script", "")
        image_sentences = section.get("image_sentences", [])
        clip = create_section_clip(images, audio_path, section_name, script_text, image_sentences)
        if clip:
            clips.append(clip)

    if not clips:
        print("  [오류] 생성된 클립이 없습니다.")
        return ""

    print("  최종 영상 렌더링 중... (수 분 소요될 수 있습니다)")
    final_video = concatenate_videoclips(clips, method="compose")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    title_slug = script_data.get("title", "economy_video")[:30].replace(" ", "_")
    output_path = os.path.join(VIDEOS_DIR, f"{timestamp}_{title_slug}.mp4")

    final_video.write_videofile(
        output_path,
        fps=VIDEO_FPS,
        codec="libx264",
        audio_codec="aac",
        temp_audiofile="temp_audio.m4a",
        remove_temp=True,
    )

    print(f"  → 영상 저장 완료: {output_path}")
    return output_path
