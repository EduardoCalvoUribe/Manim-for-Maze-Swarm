from __future__ import annotations

import copy
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from manim import *
from manim.utils.images import change_to_rgba_array

ASSETS = "assets"


class VideoMobject(ImageMobject):
    """ImageMobject subclass that plays a video at original resolution.

    Frames are extracted to disk at full resolution; only a small sliding
    cache is held in RAM to keep memory usage low.
    """

    _CACHE_SIZE = 8

    def __init__(
        self,
        path: str,
        fps: float | None = None,
        max_duration: float = 30.0,
        **kwargs,
    ):
        _fps = fps or config.frame_rate
        max_frames = int(max_duration * _fps)
        tmp = Path(tempfile.mkdtemp())
        subprocess.run(
            [
                "ffmpeg", "-i", path,
                "-r", str(_fps),
                "-frames:v", str(max_frames),
                str(tmp / "frame_%04d.png"), "-y",
            ],
            check=True, capture_output=True,
        )
        frame_paths = sorted(tmp.glob("frame_*.png"))
        if not frame_paths:
            raise RuntimeError(f"ffmpeg extracted no frames from {path}")

        self._frame_paths = [str(p) for p in frame_paths]
        self._n_frames = len(self._frame_paths)
        self._vid_fps = _fps
        self._elapsed = 0.0
        self._frame_cache: dict[int, np.ndarray] = {}

        first = change_to_rgba_array(np.array(Image.open(self._frame_paths[0]).convert("RGBA")))
        super().__init__(first, **kwargs)

        def _advance(mob, dt):
            mob._elapsed += dt
            idx = min(int(mob._elapsed * mob._vid_fps), mob._n_frames - 1)
            if idx not in mob._frame_cache:
                arr = change_to_rgba_array(
                    np.array(Image.open(mob._frame_paths[idx]).convert("RGBA"))
                )
                mob._frame_cache[idx] = arr
                if len(mob._frame_cache) > VideoMobject._CACHE_SIZE:
                    evict = min(k for k in mob._frame_cache if k != idx)
                    del mob._frame_cache[evict]
            mob.pixel_array = mob._frame_cache[idx]

        self.add_updater(_advance)

    def __deepcopy__(self, memo):
        cls = type(self)
        result = cls.__new__(cls)
        memo[id(self)] = result
        for k, v in self.__dict__.items():
            if k in ("_frame_paths", "_frame_cache"):
                setattr(result, k, v)  # share, don't duplicate
            else:
                setattr(result, k, copy.deepcopy(v, memo))
        return result


class FinalResult(Scene):
    def construct(self):
        # --- Stage 1: Maze ---
        maze = ImageMobject(f"{ASSETS}/maze.png").scale_to_fit_height(7)
        self.play(FadeIn(maze))
        self.wait(0.8)

        # --- Stage 2: Payload appears ---
        maze_payload = ImageMobject(f"{ASSETS}/maze_payload.png").scale_to_fit_height(7)
        self.play(FadeOut(maze), FadeIn(maze_payload))
        self.wait(0.8)

        # --- Stage 3: Goal appears ---
        maze_goal = ImageMobject(f"{ASSETS}/maze_payload_goal.png").scale_to_fit_height(7)
        self.play(FadeOut(maze_payload), FadeIn(maze_goal))
        self.wait(0.8)

        # --- Stage 4: Swarm animation ---
        swarm = VideoMobject(f"{ASSETS}/swarm_video.mp4")
        swarm.scale_to_fit_height(7)
        self.play(FadeOut(maze_goal), FadeIn(swarm, suspend_mobject_updating=False))
        self.wait(1.5)

        # --- Stage 5: Scale down, show key points ---
        self.play(swarm.animate(suspend_mobject_updating=False).scale(0.5).to_edge(LEFT, buff=0.5))

        point1 = Text("1. No Centralized Control", font_size=30)
        point2 = Text("2. No Global Information", font_size=30)
        points = VGroup(point1, point2).arrange(DOWN, aligned_edge=LEFT, buff=0.6)
        points.next_to(swarm, RIGHT, buff=0.8)

        self.play(Write(point1))
        self.wait(0.4)
        self.play(Write(point2))
        self.wait(1.5)

        # --- Outro ---
        question = Text("How is this possible?", font_size=40, color=YELLOW)
        question.to_edge(DOWN, buff=0.6)
        self.play(Write(question))
        self.wait(1.2)
        self.play(
            FadeOut(swarm),
            FadeOut(point1),
            FadeOut(point2),
            FadeOut(question),
        )
