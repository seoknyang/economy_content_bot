import json
import os
from collectors.youtube_collector import collect_with_transcripts
from generators.script_generator import generate_script
from generators.image_generator import generate_all_images
from generators.tts_generator import generate_all_audio
from video.video_producer import produce_video


def run_pipeline():
    print("=" * 50)
    print("  Economy Content Bot 파이프라인 시작")
    print("=" * 50)

    # 1. YouTube 인기 영상 수집
    videos = collect_with_transcripts()
    if not videos:
        print("[오류] 수집된 영상이 없습니다.")
        return

    # 2. 원고 생성
    script_data = generate_script(videos)

    # ── 검수 중단점 ──────────────────────────────
    print("\n" + "=" * 50)
    print("  [검수] 원고가 생성되었습니다.")
    print(f"  제목: {script_data.get('title', '')}")
    print("  output/scripts/ 폴더에서 확인 후 계속 진행하세요.")
    print("=" * 50)
    answer = input("  계속 진행하시겠습니까? (y/n): ").strip().lower()
    if answer != "y":
        print("  파이프라인을 중단합니다.")
        return
    # ──────────────────────────────────────────────

    # 3. 이미지 생성
    image_map = generate_all_images(script_data)

    # ── 검수 중단점 ──────────────────────────────
    print("\n" + "=" * 50)
    print("  [검수] 이미지가 생성되었습니다.")
    print("  output/images/ 폴더에서 확인 후 계속 진행하세요.")
    print("=" * 50)
    answer = input("  계속 진행하시겠습니까? (y/n): ").strip().lower()
    if answer != "y":
        print("  파이프라인을 중단합니다.")
        return
    # ──────────────────────────────────────────────

    # 4. TTS 음성 생성
    audio_map, alignment_map = generate_all_audio(script_data)

    # 5. 영상 합성
    output_path = produce_video(script_data, image_map, audio_map, alignment_map)

    print("\n" + "=" * 50)
    print("  파이프라인 완료!")
    if output_path:
        print(f"  최종 영상: {output_path}")
    print("=" * 50)
