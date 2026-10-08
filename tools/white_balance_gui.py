#!/usr/bin/env python3
"""White-balance calibration GUI for the Orbbec colour stream.

Deterministic (no ML). Streams the Orbbec RGB feed (via ROS 2), lets you drag a
rectangle over an 18% neutral grey card, and live-computes the software
white-balance gains that would neutralise that card. The gains are saved into
``Module_1/config.yaml`` under ``color.white_balance`` and applied by
``color_analysis.apply_white_balance`` at grading time.

Design constraints (see project decision):
  * Software-only. This tool NEVER reconfigures the shared Orbbec driver's
    auto-white-balance / auto-exposure, so other projects using the same driver
    are unaffected. The correction is applied to the BGR crop in this repo only.
  * Calibrate under the SAME lighting and driver settings you will scan under.
    If the driver's auto-white-balance is scene-dependent, lock it for your own
    session via your driver launch parameters (a per-launch override, not a
    change to the shared driver) for the most stable result.

Usage::

    # live Orbbec (needs ROS 2 + orbbec_camera running)
    python tools/white_balance_gui.py
    python tools/white_balance_gui.py --topic /camera/color/image_raw

    # no camera: synthetic demo (grey card under a simulated warm cast)
    python tools/white_balance_gui.py --demo

Controls:
    left-drag  draw a new card rectangle (drag inside an existing one to move it)
    w          toggle white-balance-corrected preview
    s          save gains to Module_1/config.yaml (enables white balance)
    d          disable white balance in config.yaml
    q / Esc    quit
"""
from __future__ import annotations

import argparse
import queue
import re
import sys
import threading
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE1_SCRIPTS = REPO_ROOT / "Module_1" / "scripts"
CONFIG_PATH = REPO_ROOT / "Module_1" / "config.yaml"

if str(MODULE1_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(MODULE1_SCRIPTS))

from config import load_config  # noqa: E402

DISPLAY_MAX = (960, 720)  # preview fit box (w, h)
GAIN_SMOOTH = 10          # frames averaged for stability/jitter
DEMO_CAST_BGR = np.array([0.82, 1.0, 1.18], dtype=np.float32)  # warm illuminant


# ── white-balance math ────────────────────────────────────────────────────────

def compute_gains(mean_bgr: tuple[float, float, float]) -> tuple[float, float, float]:
    """Return ``(g_b, g_g, g_r)`` green-normalised so that ``card * gains`` is
    neutral (R == G == B). ``g_g`` is always 1.0 to preserve overall brightness."""
    b, g, r = mean_bgr
    if g <= 0:
        return 1.0, 1.0, 1.0
    return (g / b if b > 0 else 1.0), 1.0, (g / r if r > 0 else 1.0)


def apply_gains(bgr: np.ndarray, gains: tuple[float, float, float]) -> np.ndarray:
    return np.clip(bgr.astype(np.float32) * np.asarray(gains, np.float32), 0, 255).astype(np.uint8)


# ── config read/write (comment-preserving) ────────────────────────────────────

def load_current_white_balance() -> tuple[bool, float, float, float]:
    wb = load_config().color.white_balance
    return wb.enabled, wb.g_b, wb.g_g, wb.g_r


def _fmt(v: float) -> str:
    return f"{v:.6f}".rstrip("0").rstrip(".")


_WB_BLOCK_RE = re.compile(
    r"  white_balance:\n"
    r"    enabled: \w+\n"
    r"    g_b: [\d.eE+-]+\n"
    r"    g_g: [\d.eE+-]+\n"
    r"    g_r: [\d.eE+-]+"
)


def save_white_balance(enabled: bool, g_b: float, g_g: float, g_r: float) -> None:
    """Write the ``color.white_balance`` block in config.yaml in place, keeping
    all surrounding comments intact."""
    text = CONFIG_PATH.read_text()
    block = (
        "  white_balance:\n"
        f"    enabled: {str(enabled).lower()}\n"
        f"    g_b: {_fmt(g_b)}\n"
        f"    g_g: {_fmt(g_g)}\n"
        f"    g_r: {_fmt(g_r)}"
    )
    text, n = _WB_BLOCK_RE.subn(block, text, count=1)
    if n != 1:
        raise RuntimeError("white_balance block not found in config.yaml")
    CONFIG_PATH.write_text(text)


# ── frame sources ─────────────────────────────────────────────────────────────

def decode_image_msg(msg) -> np.ndarray | None:
    """Decode a ``sensor_msgs/Image`` to BGR using numpy (no cv_bridge)."""
    enc = msg.encoding.lower()
    if enc in ("rgb8", "8uc3"):
        ch, is_bgr = 3, False
    elif enc in ("bgr8", "8uc4"):
        ch, is_bgr = 3, True
    else:
        raise ValueError(f"unsupported encoding {msg.encoding!r}")

    data = np.frombuffer(msg.data, dtype=np.uint8)
    step = int(msg.step) if msg.step else int(msg.width) * ch
    img = data.reshape(int(msg.height), step)[:, : int(msg.width) * ch]
    img = img.reshape(int(msg.height), int(msg.width), ch)
    return img.copy() if is_bgr else img[:, :, ::-1].copy()


def ros_frame_thread(topic: str, q: queue.Queue) -> None:
    import rclpy
    from rclpy.executors import ExternalShutdownException
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import Image

    rclpy.init()
    node = Node("white_balance_gui")
    latest: dict = {}

    def _cb(msg: Image) -> None:
        try:
            latest["frame"] = decode_image_msg(msg)
        except Exception as exc:  # noqa: BLE001
            node.get_logger().warn(f"decode failed: {exc}")

    node.create_subscription(Image, topic, _cb, qos_profile_sensor_data)
    node.get_logger().info(f"subscribed to {topic}")

    try:
        while True:
            rclpy.spin_once(node, timeout_sec=0.01)
            if "frame" in latest:
                q.put(latest.pop("frame"))
            time.sleep(0.001)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def demo_frame_thread(q: queue.Queue) -> None:
    """Synthetic grey card under a warm cast so the math/UI can be exercised
    without a camera or ROS."""
    h, w = 480, 640
    while True:
        img = np.zeros((h, w, 3), dtype=np.uint8)
        img[:] = (90, 90, 90)  # background, also cast-tinted
        # neutral grey card (RGB 150,150,150) tinted by the illuminant cast
        card = (150, 150, 150)
        img[120:360, 200:440] = np.clip(np.array(card, np.float32) * DEMO_CAST_BGR, 0, 255)
        q.put(img.astype(np.uint8))
        time.sleep(1 / 15)


# ── tkinter application ───────────────────────────────────────────────────────

class WhiteBalanceApp:
    def __init__(self, root: tk.Tk, frame_q: queue.Queue) -> None:
        self.root = root
        self.q = frame_q
        self.frame: np.ndarray | None = None
        self.scale = 1.0

        self.roi: tuple[int, int, int, int] | None = None
        self._drag_start: tuple[int, int] | None = None
        self._drag_mode: str | None = None
        self._drag_roi0: tuple[int, int, int, int] | None = None

        self.preview_wb = False
        self.gains = (1.0, 1.0, 1.0)
        self.mean_bgr = (0.0, 0.0, 0.0)
        self.gain_history: deque[tuple[float, float, float]] = deque(maxlen=GAIN_SMOOTH)

        enabled, g_b, g_g, g_r = load_current_white_balance()
        self.saved_enabled = enabled
        self.saved_gains = (g_b, g_g, g_r)

        self._build_ui()

    # ── UI construction ───────────────────────────────────────────────────────
    def _build_ui(self) -> None:
        self.root.title("White Balance Calibration (Orbbec)")
        self.canvas = tk.Canvas(self.root, width=DISPLAY_MAX[0], height=DISPLAY_MAX[1],
                                bg="black", cursor="crosshair")
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        panel = tk.Frame(self.root, padx=10, pady=10)
        panel.pack(side=tk.RIGHT, fill=tk.Y)

        self.stat = tk.StringVar()
        tk.Label(panel, textvariable=self.stat, justify=tk.LEFT,
                 font=("Courier", 11)).pack(anchor="w")

        self.hint = tk.Label(panel, justify=tk.LEFT, fg="#555", wraplength=300,
                             text=(
                                 "Left-drag: draw card box (drag inside to move)\n"
                                 "w: toggle WB preview   s: save+enable\n"
                                 "d: disable in config   q: quit\n\n"
                                 "Software-only: never touches the shared\n"
                                 "Orbbec driver AWB/exposure."
                             ))
        self.hint.pack(anchor="w", pady=8)

        tk.Button(panel, text="Save + Enable WB (s)", command=self.on_save).pack(fill="x", pady=2)
        tk.Button(panel, text="Disable WB (d)", command=self.on_disable).pack(fill="x", pady=2)
        tk.Button(panel, text="Clear box (r)", command=self.on_clear).pack(fill="x", pady=2)
        tk.Button(panel, text="Quit (q)", command=self.root.quit).pack(fill="x", pady=2)

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.root.bind("<Key>", self._on_key)

    # ── mouse handling (display coords -> original coords) ────────────────────
    def _to_orig(self, x: float, y: float) -> tuple[int, int]:
        return int(x / self.scale), int(y / self.scale)

    def _on_press(self, event) -> None:
        ox, oy = self._to_orig(event.x, event.y)
        if self.roi and self._in_roi(ox, oy):
            self._drag_mode = "move"
            self._drag_roi0 = self.roi
            self._drag_start = (ox, oy)
        else:
            self._drag_mode = "draw"
            self._drag_start = (ox, oy)
            self.roi = None

    def _on_drag(self, event) -> None:
        if self._drag_start is None or self.frame is None:
            return
        ox, oy = self._to_orig(event.x, event.y)
        h, w = self.frame.shape[:2]
        ox, oy = min(max(ox, 0), w), min(max(oy, 0), h)
        if self._drag_mode == "move" and self._drag_roi0:
            x0, y0, x1, y1 = self._drag_roi0
            sx, sy = self._drag_start
            dx, dy = ox - sx, oy - sy
            nw, nh = x1 - x0, y1 - y0
            nx0, ny0 = min(max(x0 + dx, 0), w - nw), min(max(y0 + dy, 0), h - nh)
            self.roi = (nx0, ny0, nx0 + nw, ny0 + nh)
        else:
            sx, sy = self._drag_start
            self.roi = (min(sx, ox), min(sy, oy), max(sx, ox), max(sy, oy))

    def _on_release(self, _event) -> None:
        self._drag_start = None
        self._drag_mode = None
        self._drag_roi0 = None
        if self.roi and (self.roi[2] - self.roi[0]) < 4 and (self.roi[3] - self.roi[1]) < 4:
            self.roi = None

    def _in_roi(self, ox: int, oy: int) -> bool:
        x0, y0, x1, y1 = self.roi
        return x0 <= ox <= x1 and y0 <= oy <= y1

    def _on_key(self, event) -> None:
        k = event.keysym.lower()
        if k == "q" or k == "escape":
            self.root.quit()
        elif k == "w":
            self.preview_wb = not self.preview_wb
        elif k == "s":
            self.on_save()
        elif k == "d":
            self.on_disable()
        elif k == "r":
            self.on_clear()

    # ── actions ───────────────────────────────────────────────────────────────
    def on_save(self) -> None:
        g_b, g_g, g_r = self.gains
        save_white_balance(True, g_b, g_g, g_r)
        self.saved_enabled, self.saved_gains = True, (g_b, g_g, g_r)
        self._refresh_stat(force=True)

    def on_disable(self) -> None:
        save_white_balance(False, 1.0, 1.0, 1.0)
        self.saved_enabled, self.saved_gains = False, (1.0, 1.0, 1.0)
        self._refresh_stat(force=True)

    def on_clear(self) -> None:
        self.roi = None
        self.gain_history.clear()
        self.gains = (1.0, 1.0, 1.0)

    # ── main loop ─────────────────────────────────────────────────────────────
    def _update(self) -> None:
        try:
            while True:
                self.frame = self.q.get_nowait()
        except queue.Empty:
            pass

        if self.frame is not None:
            self._compute_stats()
            self._draw()
        self.root.after(30, self._update)

    def _compute_stats(self) -> None:
        if self.roi is None:
            return
        x0, y0, x1, y1 = self.roi
        h, w = self.frame.shape[:2]
        x0, x1 = max(x0, 0), min(x1, w)
        y0, y1 = max(y0, 0), min(y1, h)
        if x1 <= x0 or y1 <= y0:
            return
        patch = self.frame[y0:y1, x0:x1].astype(np.float32)
        self.mean_bgr = tuple(float(v) for v in patch.reshape(-1, 3).mean(axis=0))
        g_b, g_g, g_r = compute_gains(self.mean_bgr)
        self.gains = (g_b, g_g, g_r)
        self.gain_history.append(self.gains)

    def _draw(self) -> None:
        img = self.frame
        if self.preview_wb:
            img = apply_gains(img, self.gains)
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        h, w = rgb.shape[:2]
        self.scale = min(DISPLAY_MAX[0] / w, DISPLAY_MAX[1] / h, 1.0)
        dw, dh = int(w * self.scale), int(h * self.scale)

        pil = Image.fromarray(rgb).resize((dw, dh))
        self._photo = ImageTk.PhotoImage(pil)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self._photo)

        if self.roi:
            x0, y0, x1, y1 = self.roi
            self.canvas.create_rectangle(x0 * self.scale, y0 * self.scale,
                                         x1 * self.scale, y1 * self.scale,
                                         outline="#ff00ff", width=2)
        self._refresh_stat()

    def _refresh_stat(self, force: bool = False) -> None:
        b, g, r = self.mean_bgr
        g_b, g_g, g_r = self.gains
        jitter = 0.0
        if len(self.gain_history) > 1:
            arr = np.array(self.gain_history)
            jitter = float(np.std(arr[:, 0]) + np.std(arr[:, 2]))
        cast = ""
        if self.roi and g > 0:
            if r > g * 1.03 and b < g * 0.97:
                cast = "warm (more red)"
            elif b > g * 1.03 and r < g * 0.97:
                cast = "cool (more blue)"
            else:
                cast = "near-neutral"
        self.stat.set(
            f"Mean BGR : ({b:6.1f}, {g:6.1f}, {r:6.1f})\n"
            f"Cast     : {cast}\n"
            f"Gains    : g_b={g_b:.4f}  g_g={g_g:.4f}  g_r={g_r:.4f}\n"
            f"Jitter   : {jitter:.4f}  (lower = settled)\n"
            f"Preview  : {'ON' if self.preview_wb else 'off'}\n"
            f"Config   : {'enabled' if self.saved_enabled else 'disabled'}\n"
            f"           {self.saved_gains[0]:.4f}/{self.saved_gains[1]:.4f}/{self.saved_gains[2]:.4f}"
        )


def main() -> None:
    p = argparse.ArgumentParser(description="Orbbec white-balance calibration GUI")
    p.add_argument("--topic", default="/camera/color/image_raw")
    p.add_argument("--demo", action="store_true", help="synthetic demo, no camera/ROS")
    args = p.parse_args()

    try:
        import tkinter as tk  # noqa: F401
        from PIL import Image, ImageTk  # noqa: F401
    except ImportError as exc:
        raise SystemExit(f"missing GUI dependency: {exc}") from exc

    import tkinter as tk  # noqa: F811

    q: queue.Queue = queue.Queue(maxsize=1)
    if args.demo:
        threading.Thread(target=demo_frame_thread, args=(q,), daemon=True).start()
    else:
        try:
            import rclpy  # noqa: F401
        except ImportError as exc:
            raise SystemExit("rclpy not found — source ROS 2 or use --demo") from exc
        threading.Thread(target=ros_frame_thread, args=(args.topic, q), daemon=True).start()

    root = tk.Tk()
    app = WhiteBalanceApp(root, q)
    root.after(30, app._update)
    root.mainloop()


if __name__ == "__main__":
    main()
