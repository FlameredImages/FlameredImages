"""Core slitscan processing engine."""

import cv2
import numpy as np


class SlitscanEngine:
    """Generates slitscan images and video from a source video.

    A slitscan works by extracting a thin slice of pixels from each video frame
    and compositing them sequentially. Different parts of the output image
    represent different moments in time.

    Modes:
        fixed   - Extract the slit from a fixed position in every frame.
                  The output width (or height) equals the number of frames sampled.
        sweep   - The slit position moves across the frame over time, scanning
                  from one side to the other. Output matches source dimensions.
    """

    def __init__(
        self,
        video_path: str,
        orientation: str = "vertical",
        mode: str = "sweep",
        slit_position: float = 0.5,
        slit_width: int = 1,
        reverse: bool = False,
    ):
        """
        Args:
            video_path: Path to source video file.
            orientation: 'vertical' (column slits) or 'horizontal' (row slits).
            mode: 'fixed' or 'sweep'.
            slit_position: For fixed mode, normalised position of the slit (0.0-1.0).
            slit_width: Width of each slit in pixels.
            reverse: Scan in reverse direction.
        """
        self.video_path = video_path
        self.orientation = orientation
        self.mode = mode
        self.slit_position = slit_position
        self.slit_width = slit_width
        self.reverse = reverse

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise FileNotFoundError(f"Cannot open video: {video_path}")

        self.frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()

        if self.frame_count <= 0:
            raise ValueError("Video has no frames")

    def _slit_axis_size(self) -> int:
        """Return the size along the slit-scan axis (width for vertical, height for horizontal)."""
        return self.frame_width if self.orientation == "vertical" else self.frame_height

    def _extract_slit(self, frame: np.ndarray, position: int) -> np.ndarray:
        """Extract a slit from a frame at the given pixel position."""
        if self.orientation == "vertical":
            end = min(position + self.slit_width, frame.shape[1])
            return frame[:, position:end]
        else:
            end = min(position + self.slit_width, frame.shape[0])
            return frame[position:end, :]

    def _place_slit(self, canvas: np.ndarray, slit: np.ndarray, output_pos: int) -> None:
        """Place a slit onto the output canvas at the given position."""
        if self.orientation == "vertical":
            w = slit.shape[1]
            end = min(output_pos + w, canvas.shape[1])
            actual_w = end - output_pos
            canvas[:, output_pos:end] = slit[:, :actual_w]
        else:
            h = slit.shape[0]
            end = min(output_pos + h, canvas.shape[0])
            actual_h = end - output_pos
            canvas[output_pos:end, :] = slit[:actual_h, :]

    def generate_still(self, max_frames: int = 0) -> np.ndarray:
        """Generate a single slitscan still image.

        Args:
            max_frames: Limit number of frames to process (0 = all).

        Returns:
            The composited slitscan image as a numpy array (BGR).
        """
        cap = cv2.VideoCapture(self.video_path)
        axis_size = self._slit_axis_size()
        frames_to_use = self.frame_count if max_frames <= 0 else min(max_frames, self.frame_count)

        if self.mode == "fixed":
            # Fixed slit: output size along scan axis = frames_to_use * slit_width
            slit_pos = int(self.slit_position * (axis_size - 1))
            if self.orientation == "vertical":
                canvas = np.zeros(
                    (self.frame_height, frames_to_use * self.slit_width, 3), dtype=np.uint8
                )
            else:
                canvas = np.zeros(
                    (frames_to_use * self.slit_width, self.frame_width, 3), dtype=np.uint8
                )

            for i in range(frames_to_use):
                ret, frame = cap.read()
                if not ret:
                    break
                slit = self._extract_slit(frame, slit_pos)
                out_pos = (frames_to_use - 1 - i) * self.slit_width if self.reverse else i * self.slit_width
                self._place_slit(canvas, slit, out_pos)

        else:  # sweep
            canvas = np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
            positions = np.linspace(0, axis_size - self.slit_width, frames_to_use).astype(int)
            if self.reverse:
                positions = positions[::-1]

            for i in range(frames_to_use):
                ret, frame = cap.read()
                if not ret:
                    break
                slit_pos = positions[i]
                slit = self._extract_slit(frame, slit_pos)
                self._place_slit(canvas, slit, slit_pos)

        cap.release()
        return canvas

    def generate_video(
        self,
        output_path: str,
        codec: str = "mp4v",
        output_fps: float = 0,
        max_frames: int = 0,
    ) -> str:
        """Generate a slitscan video showing progressive reveal.

        Each output frame shows the slitscan built up to that point in time.

        Args:
            output_path: Destination file path for output video.
            codec: FourCC codec string.
            output_fps: FPS for output video (0 = match source).
            max_frames: Limit frames to process (0 = all).

        Returns:
            The output file path.
        """
        cap = cv2.VideoCapture(self.video_path)
        axis_size = self._slit_axis_size()
        frames_to_use = self.frame_count if max_frames <= 0 else min(max_frames, self.frame_count)
        fps = output_fps if output_fps > 0 else self.fps

        if self.mode == "fixed":
            slit_pos = int(self.slit_position * (axis_size - 1))
            out_w = frames_to_use * self.slit_width
            out_h = self.frame_height
            if self.orientation == "horizontal":
                out_w = self.frame_width
                out_h = frames_to_use * self.slit_width
        else:
            out_w = self.frame_width
            out_h = self.frame_height

        fourcc = cv2.VideoWriter_fourcc(*codec)
        writer = cv2.VideoWriter(output_path, fourcc, fps, (out_w, out_h))
        canvas = np.zeros((out_h, out_w, 3), dtype=np.uint8)

        if self.mode == "sweep":
            positions = np.linspace(0, axis_size - self.slit_width, frames_to_use).astype(int)
            if self.reverse:
                positions = positions[::-1]

        for i in range(frames_to_use):
            ret, frame = cap.read()
            if not ret:
                break

            if self.mode == "fixed":
                slit = self._extract_slit(frame, slit_pos)
                out_pos = (frames_to_use - 1 - i) * self.slit_width if self.reverse else i * self.slit_width
                self._place_slit(canvas, slit, out_pos)
            else:
                slit_pos = positions[i]
                slit = self._extract_slit(frame, slit_pos)
                self._place_slit(canvas, slit, slit_pos)

            writer.write(canvas)

        writer.release()
        cap.release()
        return output_path

    def generate_frames(self, max_frames: int = 0):
        """Yield progressive slitscan frames as a generator.

        Useful for previewing or piping into other tools.

        Yields:
            (frame_index, canvas) tuples where canvas is the current slitscan state.
        """
        cap = cv2.VideoCapture(self.video_path)
        axis_size = self._slit_axis_size()
        frames_to_use = self.frame_count if max_frames <= 0 else min(max_frames, self.frame_count)

        if self.mode == "fixed":
            slit_pos = int(self.slit_position * (axis_size - 1))
            if self.orientation == "vertical":
                canvas = np.zeros(
                    (self.frame_height, frames_to_use * self.slit_width, 3), dtype=np.uint8
                )
            else:
                canvas = np.zeros(
                    (frames_to_use * self.slit_width, self.frame_width, 3), dtype=np.uint8
                )
        else:
            canvas = np.zeros((self.frame_height, self.frame_width, 3), dtype=np.uint8)
            positions = np.linspace(0, axis_size - self.slit_width, frames_to_use).astype(int)
            if self.reverse:
                positions = positions[::-1]

        for i in range(frames_to_use):
            ret, frame = cap.read()
            if not ret:
                break

            if self.mode == "fixed":
                slit = self._extract_slit(frame, slit_pos)
                out_pos = (frames_to_use - 1 - i) * self.slit_width if self.reverse else i * self.slit_width
                self._place_slit(canvas, slit, out_pos)
            else:
                slit_pos = positions[i]
                slit = self._extract_slit(frame, slit_pos)
                self._place_slit(canvas, slit, slit_pos)

            yield i, canvas.copy()

        cap.release()
