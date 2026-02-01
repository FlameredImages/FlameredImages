# Slitscan

Generate slitscan stills and video from video input.

A **slitscan** (slit-scan) effect works by extracting a thin slice of pixels from each frame of a video and compositing them together. Different parts of the output represent different moments in time, producing surreal time-displacement imagery.

## Installation

```bash
pip install -e .
```

Requires Python 3.9+ and OpenCV.

## Usage

```bash
# Basic sweep slitscan → still image
slitscan input.mp4 -o output.png

# Fixed-position slit at center → still image
slitscan input.mp4 --mode fixed -o output.png

# Sweep slitscan → progressive-reveal video
slitscan input.mp4 --output-video output.mp4

# Generate both still and video at once
slitscan input.mp4 -o still.png --output-video reveal.mp4

# Horizontal slits, 3px wide, reversed
slitscan input.mp4 --orientation horizontal --slit-width 3 --reverse -o output.png

# Live preview while processing
slitscan input.mp4 --preview -o output.png

# Limit to first 300 frames
slitscan input.mp4 --max-frames 300 -o output.png
```

## Modes

### Sweep (default)

The slit position moves across the frame over time, scanning from one edge to the other. The output has the same dimensions as the source video. Each column (or row) of the output comes from a progressively later frame.

### Fixed

The slit is extracted from the same position in every frame. The output width (or height) equals `num_frames × slit_width`. This produces a temporal cross-section of the video at one spatial location.

## Options

| Option | Default | Description |
|---|---|---|
| `-o, --output` | | Output still image path |
| `--output-video` | | Output video path |
| `--orientation` | `vertical` | `vertical` (column slits) or `horizontal` (row slits) |
| `--mode` | `sweep` | `sweep` or `fixed` |
| `--slit-position` | `0.5` | Fixed mode: normalised position (0.0–1.0) |
| `--slit-width` | `1` | Slit width in pixels |
| `--reverse` | off | Reverse scan direction |
| `--max-frames` | `0` (all) | Limit number of frames to process |
| `--codec` | `mp4v` | FourCC codec for output video |
| `--output-fps` | source fps | FPS for output video |
| `--preview` | off | Show live preview window |

## Python API

```python
from slitscan.engine import SlitscanEngine

engine = SlitscanEngine(
    video_path="input.mp4",
    orientation="vertical",
    mode="sweep",
    slit_width=1,
)

# Generate a still image (numpy BGR array)
image = engine.generate_still()

# Generate a progressive-reveal video
engine.generate_video("output.mp4")

# Iterate frames for custom processing
for idx, canvas in engine.generate_frames():
    # canvas is the slitscan state after frame idx
    pass
```

## License

MIT
