import os
import re
import numpy as np
from datetime import datetime
from PIL import Image
from moviepy import (
    ImageClip, AudioFileClip, TextClip, CompositeVideoClip,
    concatenate_videoclips, VideoClip
)
from config.settings import VIDEO_RESOLUTION, VIDEO_FPS, VIDEOS_DIR


MAX_SUBTITLE_CHARS = 25


def _make_ken_burns_clip(img_path: str, duration: float, w: int, h: int):
    """줌인 Ken Burns 효과 클립 생성 (정적 이미지 → 동적 클립)."""
    src = Image.open(img_path).convert("RGB")
    # 1.3배 크기로 로드해 크롭 여유 확보
    src = src.resize((int(w * 1.3), int(h * 1.3)), Image.LANCZOS)
    src_arr = np.array(src)
    sh, sw = src_arr.shape[:2]

    def make_frame(t):
        progress = t / max(duration, 0.001)
        # 크롭 영역을 점점 줄임 → 줌인 효과
        crop_w = max(int(sw * (1.0 - 0.2 * progress)), w)
        crop_h = max(int(sh * (1.0 - 0.2 * progress)), h)
        x1 = (sw - crop_w) // 2
        y1 = (sh - crop_h) // 2
        cropped = src_arr[y1:y1 + crop_h, x1:x1 + crop_w]
        return np.array(Image.fromarray(cropped).resize((w, h), Image.LANCZOS))

    return VideoClip(make_frame, duration=duration)


def _split_sentences(text: str) -> list[str]:
    """문장 단위로 분리 후 25자 초과 시 추가 분할합니다."""
    sentences = re.split(r'(?<=[.!?])\s+|(?<=다)\s+|(?<=요)\s+|(?<=죠)\s+', text.strip())
    result = []
    for s in sentences:
        s = s.strip()
        if not s:
            continue
        while len(s) > MAX_SUBTITLE_CHARS:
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


# ── Alignment 유틸리티 ──────────────────────────────────────────────────────

def _word_to_char_alignment(word_alignment: dict, full_text: str) -> dict:
    """edge-tts word-level alignment을 character-level alignment으로 변환합니다.

    각 단어의 시간을 글자 수에 비례해 분배하고, 단어 사이 공백은 다음 단어
    시작 시각까지 선형 보간합니다.
    """
    words = word_alignment.get("words", [])
    starts = word_alignment.get("word_start_times_seconds", [])
    ends = word_alignment.get("word_end_times_seconds", [])

    if not words or not full_text:
        return {}

    n = len(full_text)
    char_starts = [0.0] * n
    char_ends = [ends[-1] if ends else 0.0] * n

    search_pos = 0
    for word, t_start, t_end in zip(words, starts, ends):
        pos = full_text.find(word, search_pos)
        if pos == -1:
            continue
        wlen = len(word)
        for i in range(wlen):
            frac = i / wlen
            char_starts[pos + i] = t_start + (t_end - t_start) * frac
            char_ends[pos + i] = t_start + (t_end - t_start) * ((i + 1) / wlen)
        search_pos = pos + wlen

    return {
        "characters": list(full_text),
        "character_start_times_seconds": char_starts,
        "character_end_times_seconds": char_ends,
    }


def _find_in_alignment(alignment: dict, text: str, search_from: int = 0) -> tuple:
    """alignment에서 text의 발화 시각을 반환합니다.

    Returns:
        (start_time, end_time, next_search_from, char_pos)
        찾지 못하면 start_time=None, end_time=None
    """
    chars = alignment.get("characters", [])
    starts = alignment.get("character_start_times_seconds", [])
    ends = alignment.get("character_end_times_seconds", [])

    if not chars or not starts or not ends:
        return None, None, search_from, -1

    aligned_text = "".join(chars)
    stripped = text.strip()
    if not stripped:
        return None, None, search_from, -1

    pos = aligned_text.find(stripped, search_from)
    if pos == -1:
        return None, None, search_from, -1

    end_pos = min(pos + len(stripped) - 1, len(ends) - 1)
    return starts[pos], ends[end_pos], pos + len(stripped), pos


def _resolve_image_times(alignment: dict, image_sentences: list[str], audio_duration: float) -> list[tuple]:
    """각 이미지의 (start_time, end_time)을 alignment 기반으로 계산합니다.

    찾지 못한 구간은 인접 시각을 기준으로 글자 수 비례 보간합니다.
    """
    raw = []
    search_from = 0
    for sentence in image_sentences:
        t_start, t_end, search_from, _ = _find_in_alignment(alignment, sentence, search_from)
        raw.append((t_start, t_end))

    # None 구간 보간
    filled = list(raw)
    n = len(filled)
    i = 0
    while i < n:
        if filled[i][0] is None:
            gap_start = filled[i - 1][1] if i > 0 and filled[i - 1][0] is not None else 0.0
            j = i
            while j < n and filled[j][0] is None:
                j += 1
            gap_end = filled[j][0] if j < n else audio_duration
            total_chars = sum(len(image_sentences[k]) for k in range(i, j)) or 1
            t = gap_start
            for k in range(i, j):
                dur = (gap_end - gap_start) * (len(image_sentences[k]) or 1) / total_chars
                filled[k] = (t, t + dur)
                t += dur
            i = j
        else:
            i += 1

    return filled


# ── 클립 생성 ───────────────────────────────────────────────────────────────

def create_section_clip(images: list[str], audio_path: str, section_name: str,
                        script_text: str = "", image_sentences: list[str] = None,
                        alignment: dict = None, ken_burns_count: int = 0):
    """이미지↔문장 1:1 매칭으로 이미지와 자막을 싱크 맞춰 합성합니다.

    alignment가 제공되면 ElevenLabs character-level 타임스탬프를 사용하고,
    없으면 글자 수 비례 방식으로 폴백합니다.
    """
    if not os.path.exists(audio_path):
        return None

    audio = AudioFileClip(audio_path)
    audio_duration = audio.duration
    w, h = VIDEO_RESOLUTION

    valid_images = [p for p in (images or []) if os.path.exists(p)]

    # 이미지-문장 페어 구성
    if image_sentences and valid_images and len(image_sentences) == len(valid_images):
        pairs = list(zip(valid_images, image_sentences))
    elif valid_images and script_text:
        sentences = _split_sentences(script_text)
        n = len(valid_images)
        groups = [""] * n
        for idx, s in enumerate(sentences):
            groups[min(idx * n // len(sentences), n - 1)] += s + " "
        pairs = [(img, g.strip()) for img, g in zip(valid_images, groups)]
        image_sentences = [g.strip() for g in groups]
    elif valid_images:
        pairs = [(img, "") for img in valid_images]
        image_sentences = [""] * len(valid_images)
    else:
        pairs = []
        image_sentences = []

    if not pairs:
        from moviepy import ColorClip
        base = ColorClip(size=VIDEO_RESOLUTION, color=(0, 0, 0), duration=audio_duration)
        return base.with_audio(audio)

    # word-level alignment(edge-tts)이면 character-level로 변환
    if alignment and "words" in alignment:
        alignment = _word_to_char_alignment(alignment, script_text)

    # ── alignment 기반 타이밍 ───────────────────────────────────────────────
    use_alignment = (
        alignment
        and alignment.get("characters")
        and image_sentences
        and any(s for s in image_sentences)
    )

    if use_alignment:
        image_times = _resolve_image_times(alignment, image_sentences, audio_duration)
        aligned_text = "".join(alignment.get("characters", []))
    else:
        image_times = None

    image_clips = []
    subtitle_clips = []

    if use_alignment:
        for idx, ((img_path, sentence), (t_start, t_end)) in enumerate(zip(pairs, image_times)):
            img_dur = max(t_end - t_start, 0.1)

            if idx < ken_burns_count:
                image_clips.append(_make_ken_burns_clip(img_path, img_dur, w, h))
            else:
                image_clips.append(
                    ImageClip(img_path).resized(VIDEO_RESOLUTION).with_duration(img_dur)
                )

            # 자막: 각 sub-sentence의 정확한 발화 시각 탐색
            sub_sentences = _split_sentences(sentence) if sentence else []
            if sub_sentences:
                # 이 sentence가 aligned_text에서 시작하는 위치 찾기
                sentence_pos = aligned_text.find(sentence.strip())
                sub_search = sentence_pos if sentence_pos != -1 else 0

                for sub_s in sub_sentences:
                    s_start, s_end, sub_search, _ = _find_in_alignment(
                        alignment, sub_s, sub_search
                    )
                    if s_start is not None:
                        sub_dur = max(s_end - s_start, 0.05)
                        clip = _make_subtitle_clip(sub_s, sub_dur, s_start, w, h)
                    else:
                        # fallback: 이미지 구간 내 비례 배분
                        sub_dur = img_dur / len(sub_sentences)
                        fallback_start = t_start + sub_sentences.index(sub_s) * sub_dur
                        clip = _make_subtitle_clip(sub_s, sub_dur, fallback_start, w, h)
                    if clip:
                        subtitle_clips.append(clip)

    else:
        # ── 글자 수 비례 폴백 ────────────────────────────────────────────────
        total_chars = sum(len(sentence) for _, sentence in pairs) or len(pairs)
        current_time = 0.0

        for idx, (img_path, sentence) in enumerate(pairs):
            char_count = len(sentence) if sentence else 1
            img_dur = audio_duration * (char_count / total_chars)

            if idx < ken_burns_count:
                image_clips.append(_make_ken_burns_clip(img_path, img_dur, w, h))
            else:
                image_clips.append(
                    ImageClip(img_path).resized(VIDEO_RESOLUTION).with_duration(img_dur)
                )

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


def produce_video(script_data: dict, image_map: dict, audio_map: dict,
                  alignment_map: dict = None) -> str:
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
        alignment = (alignment_map or {}).get(section_name)

        clip = create_section_clip(
            images, audio_path, section_name,
            script_text, image_sentences, alignment,
            ken_burns_count=2 if section_name == "도입부" else 0,
        )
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
