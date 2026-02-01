"""Command-line interface for slitscan."""

import argparse
import os
import sys

import cv2

from slitscan.engine import SlitscanEngine


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="slitscan",
        description="Generate slitscan stills and video from video input.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
examples:
  # Sweep slitscan still from a video (default)
  slitscan input.mp4 -o output.png

  # Fixed-position vertical slit at center, output as video
  slitscan input.mp4 --mode fixed --output-video output.mp4

  # Horizontal sweep with 3px slit width
  slitscan input.mp4 --orientation horizontal --slit-width 3 -o output.png

  # Reverse sweep, limit to first 500 frames
  slitscan input.mp4 --reverse --max-frames 500 -o output.png

  # Generate both still and video
  slitscan input.mp4 -o still.png --output-video reveal.mp4
""",
    )

    parser.add_argument("input", help="Path to input video file")
    parser.add_argument(
        "-o", "--output", default=None, help="Output still image path (e.g. output.png)"
    )
    parser.add_argument(
        "--output-video", default=None, help="Output video path (e.g. output.mp4)"
    )
    parser.add_argument(
        "--orientation",
        choices=["vertical", "horizontal"],
        default="vertical",
        help="Slit orientation (default: vertical)",
    )
    parser.add_argument(
        "--mode",
        choices=["sweep", "fixed"],
        default="sweep",
        help="Scan mode: 'sweep' moves slit across frame, 'fixed' samples from one position (default: sweep)",
    )
    parser.add_argument(
        "--slit-position",
        type=float,
        default=0.5,
        help="For fixed mode: normalised slit position 0.0-1.0 (default: 0.5 = center)",
    )
    parser.add_argument(
        "--slit-width",
        type=int,
        default=1,
        help="Width of each slit in pixels (default: 1)",
    )
    parser.add_argument(
        "--reverse", action="store_true", help="Reverse the scan direction"
    )
    parser.add_argument(
        "--max-frames",
        type=int,
        default=0,
        help="Max frames to process, 0 = all (default: 0)",
    )
    parser.add_argument(
        "--codec",
        default="mp4v",
        help="FourCC codec for output video (default: mp4v)",
    )
    parser.add_argument(
        "--output-fps",
        type=float,
        default=0,
        help="FPS for output video, 0 = match source (default: 0)",
    )
    parser.add_argument(
        "--preview", action="store_true", help="Show live preview window while processing"
    )

    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    if not os.path.isfile(args.input):
        print(f"Error: input file not found: {args.input}", file=sys.stderr)
        return 1

    if not args.output and not args.output_video and not args.preview:
        print(
            "Error: specify at least one of --output, --output-video, or --preview",
            file=sys.stderr,
        )
        return 1

    engine = SlitscanEngine(
        video_path=args.input,
        orientation=args.orientation,
        mode=args.mode,
        slit_position=args.slit_position,
        slit_width=args.slit_width,
        reverse=args.reverse,
    )

    print(f"Source: {args.input}")
    print(f"  {engine.frame_width}x{engine.frame_height}, {engine.frame_count} frames, {engine.fps:.1f} fps")
    print(f"  Mode: {args.mode} | Orientation: {args.orientation} | Slit width: {args.slit_width}px")

    # If only generating a still (no video, no preview), use the fast path
    if args.output and not args.output_video and not args.preview:
        print("Generating slitscan still...")
        image = engine.generate_still(max_frames=args.max_frames)
        cv2.imwrite(args.output, image)
        print(f"Saved still: {args.output} ({image.shape[1]}x{image.shape[0]})")
        return 0

    # If only generating a video (no still, no preview), use the fast path
    if args.output_video and not args.output and not args.preview:
        print("Generating slitscan video...")
        engine.generate_video(
            output_path=args.output_video,
            codec=args.codec,
            output_fps=args.output_fps,
            max_frames=args.max_frames,
        )
        print(f"Saved video: {args.output_video}")
        return 0

    # Combined mode: iterate frames, optionally write video and/or show preview,
    # then save the final frame as the still.
    writer = None
    if args.output_video:
        axis_size = engine.frame_width if args.orientation == "vertical" else engine.frame_height
        frames_to_use = engine.frame_count if args.max_frames <= 0 else min(args.max_frames, engine.frame_count)
        fps = args.output_fps if args.output_fps > 0 else engine.fps

        if args.mode == "fixed":
            out_w = frames_to_use * args.slit_width
            out_h = engine.frame_height
            if args.orientation == "horizontal":
                out_w = engine.frame_width
                out_h = frames_to_use * args.slit_width
        else:
            out_w = engine.frame_width
            out_h = engine.frame_height

        fourcc = cv2.VideoWriter_fourcc(*args.codec)
        writer = cv2.VideoWriter(args.output_video, fourcc, fps, (out_w, out_h))

    last_canvas = None
    total = engine.frame_count if args.max_frames <= 0 else min(args.max_frames, engine.frame_count)

    print("Processing frames...")
    for idx, canvas in engine.generate_frames(max_frames=args.max_frames):
        last_canvas = canvas
        if writer:
            writer.write(canvas)
        if args.preview:
            cv2.imshow("Slitscan Preview", canvas)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                print("Preview cancelled by user")
                break
        if (idx + 1) % 100 == 0 or idx + 1 == total:
            print(f"  {idx + 1}/{total} frames", end="\r")

    print()

    if writer:
        writer.release()
        print(f"Saved video: {args.output_video}")

    if args.output and last_canvas is not None:
        cv2.imwrite(args.output, last_canvas)
        print(f"Saved still: {args.output} ({last_canvas.shape[1]}x{last_canvas.shape[0]})")

    if args.preview:
        cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    sys.exit(main())
