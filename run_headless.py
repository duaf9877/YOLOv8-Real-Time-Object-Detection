"""
run_headless.py
---------------
Run object detection WITHOUT the Tkinter GUI.
Opens an OpenCV window directly.

Usage
-----
    # Webcam
    python run_headless.py

    # Webcam index 1
    python run_headless.py --source 1

    # Video file
    python run_headless.py --source path/to/video.mp4

    # Save output
    python run_headless.py --source video.mp4 --save

    # Custom confidence
    python run_headless.py --confidence 0.35

Press 'q' or ESC to quit.
Press 's' to screenshot current frame.
Press '+' / '-' to adjust confidence live.
"""

from __future__ import annotations

import argparse
import sys
import os
import time

import cv2

sys.path.insert(0, os.path.dirname(__file__))

from src.detector import YOLODetector
from src.renderer import FrameRenderer
from src.video_source import VideoSource, VideoSourceError, VideoWriter


def parse_args():
    p = argparse.ArgumentParser(description="YOLOv8 Real-Time Object Detection (headless)")
    p.add_argument("--source",     default="0",       help="0=webcam, or path to video file")
    p.add_argument("--model",      default="yolov8n.pt", help="YOLOv8 model weights")
    p.add_argument("--confidence", type=float, default=0.40, help="Confidence threshold (0-1)")
    p.add_argument("--save",       action="store_true", help="Save output video to outputs/")
    p.add_argument("--no-panel",   action="store_true", help="Hide right-side stats panel")
    p.add_argument("--width",      type=int, default=1280, help="Max display width")
    p.add_argument("--height",     type=int, default=720,  help="Max display height")
    return p.parse_args()


def main():
    args = parse_args()

    # Resolve source
    source = args.source
    try:
        source = int(source)
    except ValueError:
        pass  # it's a file path

    print(f"\n{'='*60}")
    print("  YOLOv8 Real-Time Object Detection")
    print(f"  Model      : {args.model}")
    print(f"  Source     : {source}")
    print(f"  Confidence : {args.confidence}")
    print(f"{'='*60}\n")

    # Load detector
    print("Loading model…")
    detector = YOLODetector(model_path=args.model, confidence_threshold=args.confidence)
    detector.load()
    renderer = FrameRenderer(detector, show_stats_panel=not args.no_panel)
    print(f"Model loaded. Classes: {len(detector.class_names)}\n")

    # Open video source
    try:
        video = VideoSource(source=source)
        video.open()
    except VideoSourceError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

    print(f"Source opened: {video.width}×{video.height} @ {video.actual_fps:.1f} FPS")

    # Optional writer
    writer = None
    if args.save:
        ts = time.strftime("%Y%m%d_%H%M%S")
        out_path = os.path.join("outputs", f"detection_{ts}.mp4")
        os.makedirs("outputs", exist_ok=True)
        writer = VideoWriter(out_path, video.actual_fps or 30, video.width, video.height)
        writer.open()
        print(f"Saving output → {out_path}")

    print("\nControls: [q/ESC] Quit  [s] Screenshot  [+/-] Confidence\n")

    cv2.namedWindow("YOLOv8 Detection", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("YOLOv8 Detection", args.width, args.height)

    try:
        for frame in video.frames():
            result = detector.detect(frame)
            annotated = renderer.render(frame, result)

            if writer:
                writer.write(annotated)

            # Resize for display
            from src.renderer import FrameRenderer as FR
            display = FR.resize_for_display(annotated, args.width, args.height)
            cv2.imshow("YOLOv8 Detection", display)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):  # q or ESC
                break
            elif key == ord("s"):
                ts = time.strftime("%Y%m%d_%H%M%S")
                path = f"screenshot_{ts}.jpg"
                cv2.imwrite(path, annotated)
                print(f"Screenshot saved: {path}")
            elif key == ord("+"):
                detector.confidence_threshold = min(0.95, detector.confidence_threshold + 0.05)
                print(f"Confidence → {detector.confidence_threshold:.2f}")
            elif key == ord("-"):
                detector.confidence_threshold = max(0.05, detector.confidence_threshold - 0.05)
                print(f"Confidence → {detector.confidence_threshold:.2f}")

    except KeyboardInterrupt:
        print("\nInterrupted by user.")
    finally:
        video.close()
        if writer:
            writer.close()
            print(f"\nOutput saved: {writer.output_path}  ({writer.frames_written} frames)")
        cv2.destroyAllWindows()

    # Session summary
    print("\n── Session Summary ──────────────────────────────")
    print(f"  Frames processed : {detector.total_frames_processed}")
    print(f"  Total detections : {detector.total_detections}")
    print("  Top classes:")
    top = sorted(detector.session_class_counts.items(), key=lambda x: -x[1])[:10]
    for cls, cnt in top:
        print(f"    {cls:<20} {cnt}")
    print("─────────────────────────────────────────────────\n")


if __name__ == "__main__":
    main()
