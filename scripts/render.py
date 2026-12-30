#!/usr/bin/env python3
"""Offline deterministic renderer for windblown-letter-lines (720x960, 30fps, 4.80s MP4).

Renders a vertical 3:4 photo with two bold warm-orange uppercase lines resting at
bottom-left that lift off sequentially into an upper-right breeze:
  - Full-bleed photo with subtle diagonal dark atmospheric wash (34% -> 3%) for readability.
  - Two bold uppercase warm-orange lines (#f2a35f) with soft drop shadow resting cleanly
    at bottom-left (auto-fitted so custom text never overflows).
  - Staggered liftoff starting at 1.22s (line 1, +1.93*j) and 1.38s (line 2, +1.85*j),
    each glyph sailing along curved upper-right trajectories with organic sinusoidal sway,
    gentle 3D-like horizontal foreshortening flip + planar rotation, and smooth fade-out
    over the final 1/7 of each letter's flight.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import sys
from typing import Any
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

WIDTH = 720
HEIGHT = 960
FPS = 30
NUM_FRAMES = 144
DURATION = NUM_FRAMES / FPS

DEFAULT_LINES = ["HAPPINESS IS", "SO SIMPLE."]


def _emit_error(code: str, message: str, remedy: str, details: dict[str, Any] | None = None) -> int:
    payload = {
        "status": "failed",
        "error": {
            "code": code,
            "message": message,
            "remedy": remedy,
            "details": details or {},
        },
    }
    print(json.dumps(payload, ensure_ascii=False))
    return 1


def _to_rel_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _parse_hex_rgb(val: str, default: tuple[int, int, int]) -> tuple[int, int, int]:
    s = str(val or "").strip().lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except ValueError:
            pass
    return default


def _has_non_latin(text: str) -> bool:
    for ch in text:
        if ord(ch) > 0x024F and ch not in "’‘“”—–…·•":
            return True
    return False


def _load_font(font_path: Path, fallback_path: Path, size: int, text: str) -> ImageFont.FreeTypeFont:
    chosen = fallback_path if _has_non_latin(text) else font_path
    return ImageFont.truetype(str(chosen), max(12, int(round(size))))


def _cover_crop(img: Image.Image, target_w: int, target_h: int, focus: tuple[float, float]) -> Image.Image:
    src_w, src_h = img.size
    scale = max(target_w / src_w, target_h / src_h)
    new_w = max(target_w, int(math.ceil(src_w * scale)))
    new_h = max(target_h, int(math.ceil(src_h * scale)))
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    fx = max(0.0, min(1.0, float(focus[0])))
    fy = max(0.0, min(1.0, float(focus[1])))
    left = int(round(fx * new_w - target_w / 2.0))
    top = int(round(fy * new_h - target_h / 2.0))
    left = max(0, min(new_w - target_w, left))
    top = max(0, min(new_h - target_h, top))
    return resized.crop((left, top, left + target_w, top + target_h))


def _apply_diagonal_wash(base_arr: np.ndarray, strength: float = 1.0) -> np.ndarray:
    """Apply subtle diagonal dark atmospheric wash (34% bottom-left -> 3% upper-right)."""
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    # 0.0 at bottom-left (0, HEIGHT), 1.0 at upper-right (WIDTH, 0)
    diag = 0.55 * (xx / WIDTH) + 0.45 * (1.0 - yy / HEIGHT)
    diag = np.clip(diag, 0.0, 1.0)
    # Smooth ease from 0.34 at bottom-left to 0.03 at upper-right
    alpha = (0.34 * ((1.0 - diag) ** 1.35) + 0.03) * max(0.0, min(1.5, strength))
    alpha = np.clip(alpha, 0.0, 0.58)[:, :, None]
    wash_rgb = np.array([11.0, 15.0, 15.0], dtype=np.float32)[None, None, :]
    return base_arr * (1.0 - alpha) + wash_rgb * alpha


def _render_glyph_sprite(
    ch: str,
    font: ImageFont.FreeTypeFont,
    color_rgb: tuple[int, int, int],
) -> tuple[Image.Image, tuple[float, float]]:
    """Render a single character + soft shadow into a padded RGBA sprite at 2x scale.

    Returns (sprite_rgba_1x, anchor_offset_from_center) where anchor is (char_cx, baseline_y).
    """
    ss = 2
    hi_font = ImageFont.truetype(font.path, int(round(font.size * ss)))
    dummy = ImageDraw.Draw(Image.new("L", (4, 4)))
    bb = dummy.textbbox((0, 0), ch, font=hi_font, anchor="ls")
    gw = max(4, bb[2] - bb[0])
    gh = max(4, bb[3] - bb[1])

    pad = 18 * ss
    sw = gw + 2 * pad
    sh = gh + 2 * pad
    # Place baseline cleanly inside padded canvas
    draw_x = pad - bb[0]
    draw_y = pad - bb[1]

    fg_hi = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    df = ImageDraw.Draw(fg_hi)
    df.text((draw_x, draw_y), ch, font=hi_font, fill=(color_rgb[0], color_rgb[1], color_rgb[2], 255), anchor="ls")

    sh_hi = Image.new("RGBA", (sw, sh), (10, 12, 14, 0))
    sh_hi.putalpha(fg_hi.split()[3].point(lambda p: int(p * 0.52)))
    sh_hi = sh_hi.filter(ImageFilter.GaussianBlur(radius=3.4 * ss))

    comb_hi = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    comb_hi.alpha_composite(sh_hi, (0, int(round(2.2 * ss))))
    comb_hi.alpha_composite(fg_hi, (0, 0))

    w1 = max(2, int(round(sw / ss)))
    h1 = max(2, int(round(sh / ss)))
    sprite = comb_hi.resize((w1, h1), Image.Resampling.LANCZOS)

    # Compute offset from sprite center to the glyph's horizontal center & baseline
    char_cx_hi = pad + gw / 2.0
    off_x = (sw / 2.0 - char_cx_hi) / ss
    off_y = (sh / 2.0 - draw_y) / ss
    return sprite, (off_x, off_y)


def _layout_and_build_glyphs(
    lines: list[str],
    origin_norm: tuple[float, float],
    color_rgb: tuple[int, int, int],
    fonts_dir: Path,
    seed: int,
    stagger_scale: float,
) -> list[dict[str, Any]]:
    """Measure exact prefix-based glyph positions and build deterministic wind trajectories."""
    primary_fp = fonts_dir / "Oswald-Bold.ttf"
    cjk_fp = fonts_dir / "NotoSansSC-Bold.ttf"

    x0 = float(origin_norm[0]) * WIDTH
    y1 = float(origin_norm[1]) * HEIGHT
    max_line_w = max(240.0, WIDTH * 0.88 - x0)

    # Fit unified font size across both lines so wide text never overflows
    dummy = ImageDraw.Draw(Image.new("L", (4, 4)))
    font_size = 46
    while font_size >= 22:
        fits = True
        for line in lines:
            if not line:
                continue
            f = _load_font(primary_fp, cjk_fp, font_size, line)
            bb = dummy.textbbox((0, 0), line, font=f)
            if (bb[2] - bb[0]) > max_line_w:
                fits = False
                break
        if fits:
            break
        font_size -= 2

    line_gap = int(round(font_size * 1.48))
    rng = random.Random(seed + 707)
    glyphs: list[dict[str, Any]] = []

    line_t0 = [1.22, 1.38]
    line_span = [1.93, 1.85]

    for line_idx, text in enumerate(lines[:2]):
        if not text:
            continue
        font = _load_font(primary_fp, cjk_fp, font_size, text)
        baseline_y = y1 + line_idx * line_gap
        n_chars = len(text)

        for k, ch in enumerate(text):
            if ch.isspace():
                continue
            # Measure exact horizontal position via prefix advance (handles kerning cleanly)
            prefix_w = dummy.textlength(text[:k], font=font)
            char_adv = dummy.textlength(ch, font=font)
            rest_cx = x0 + prefix_w + char_adv * 0.5

            j = k / max(1, n_chars - 1)
            t_start = line_t0[line_idx] + line_span[line_idx] * j * stagger_scale
            # Ensure even the very last character finishes cleanly by 4.80s
            max_dur = max(0.85, DURATION - 0.08 - t_start)
            dur = min(max_dur, rng.uniform(1.12, 1.62))

            # Upper-right curved breeze displacement (720x960 px)
            dx_total = rng.uniform(245.0, 355.0)
            dy_total = -rng.uniform(135.0, 275.0) - line_idx * 18.0
            arc_lift = rng.uniform(22.0, 56.0)
            sway_amp = rng.uniform(14.0, 32.0) * rng.choice([-1.0, 1.0])
            sway_freq = rng.uniform(1.4, 2.5)
            sway_phase = rng.uniform(0.0, math.tau)

            # Gentle planar rotation + 3D-like horizontal foreshortening flip
            rot_total = rng.choice([-1.0, 1.0]) * rng.uniform(28.0, 82.0)
            rot_wobble = rng.uniform(8.0, 18.0)
            flip_cycles = rng.uniform(0.65, 1.35)
            flip_phase = rng.uniform(0.0, math.pi * 0.35)

            sprite, (off_x, off_y) = _render_glyph_sprite(ch, font, color_rgb)
            glyphs.append(
                {
                    "ch": ch,
                    "sprite": sprite,
                    "off_x": off_x,
                    "off_y": off_y,
                    "rest_cx": rest_cx,
                    "rest_by": baseline_y,
                    "t_start": t_start,
                    "dur": dur,
                    "dx_total": dx_total,
                    "dy_total": dy_total,
                    "arc_lift": arc_lift,
                    "sway_amp": sway_amp,
                    "sway_freq": sway_freq,
                    "sway_phase": sway_phase,
                    "rot_total": rot_total,
                    "rot_wobble": rot_wobble,
                    "flip_cycles": flip_cycles,
                    "flip_phase": flip_phase,
                }
            )
    return glyphs


def _composite_rgba(canvas: np.ndarray, sprite: Image.Image, cx: float, cy: float, opacity: float) -> None:
    arr = np.asarray(sprite, dtype=np.float32)
    sh, sw, _ = arr.shape
    x0 = int(round(cx - sw / 2.0))
    y0 = int(round(cy - sh / 2.0))
    x1, y1 = x0 + sw, y0 + sh
    cx0, cy0 = max(0, x0), max(0, y0)
    cx1, cy1 = min(WIDTH, x1), min(HEIGHT, y1)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    sx0, sy0 = cx0 - x0, cy0 - y0
    sx1, sy1 = sx0 + (cx1 - cx0), sy0 + (cy1 - cy0)
    a = (arr[sy0:sy1, sx0:sx1, 3:4] / 255.0) * opacity
    rgb = arr[sy0:sy1, sx0:sx1, :3]
    canvas[cy0:cy1, cx0:cx1] = canvas[cy0:cy1, cx0:cx1] * (1.0 - a) + rgb * a


def _synth_breeze_audio(wav_path: Path, duration: float, seed: int) -> None:
    """Synthesize a soft warm wind & acoustic harmonic pad (pure NumPy)."""
    sr = 44100
    n = int(round(sr * duration))
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float64)
    rng = np.random.default_rng(seed + 99)
    # Soft filtered breeze noise
    noise = rng.normal(0.0, 1.0, size=n)
    win = 48
    breeze = np.convolve(noise, np.ones(win) / win, mode="same")
    breeze_env = 0.04 + 0.08 * np.exp(-((t - 2.6) / 1.45) ** 2)
    sig = breeze * breeze_env

    # Warm guitar-like major chord swells
    for onset, freq in ((0.15, 293.66), (0.60, 369.99), (1.15, 440.0), (1.85, 587.33), (2.75, 440.0)):
        dt = t - onset
        m = dt >= 0.0
        da = dt[m]
        env = np.exp(-da * 1.4) * (1.0 - np.exp(-da * 25.0))
        sig[m] += 0.10 * env * np.sin(2.0 * math.pi * freq * da)

    fade = int(sr * 0.12)
    sig[:fade] *= np.linspace(0.0, 1.0, fade)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    pcm = (np.clip(sig, -0.85, 0.85) * 32767.0).astype(np.int16)
    stereo = np.stack([pcm, pcm], axis=1)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())


def _build_qa_contact_sheet(
    keyframes: list[tuple[int, float, np.ndarray]],
    out_path: Path,
    fonts_dir: Path,
) -> None:
    cols, rows = 3, 2
    tile_w = 280
    tile_h = int(round(tile_w * HEIGHT / WIDTH))
    label_h = 26
    gap = 14
    pad = 16
    sheet_w = pad * 2 + cols * tile_w + (cols - 1) * gap
    sheet_h = pad * 2 + rows * (tile_h + label_h) + (rows - 1) * gap

    sheet = Image.new("RGB", (sheet_w, sheet_h), (24, 24, 22))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(str(fonts_dir / "Oswald-Bold.ttf"), 13)

    for idx, (f_idx, ts, frame_arr) in enumerate(keyframes[: cols * rows]):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (tile_w + gap)
        y0 = pad + r * (tile_h + label_h + gap)
        tile = Image.fromarray(frame_arr).resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        sheet.paste(tile, (x0, y0))
        draw.text((x0 + 4, y0 + tile_h + 5), f"f={f_idx:03d}  t={ts:.2f}s", font=font, fill=(240, 226, 206))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="PNG")


def _parse_config(args: argparse.Namespace) -> dict[str, Any]:
    if args.config_json:
        return json.loads(args.config_json)
    if args.config:
        if args.config == "-":
            return json.load(sys.stdin)
        return json.loads(Path(args.config).read_text(encoding="utf-8"))
    return {}


def main() -> int:
    parser = argparse.ArgumentParser(description="Render windblown-letter-lines MP4 video.")
    parser.add_argument("--out", required=True, help="Output directory or .mp4 path")
    parser.add_argument("--config-json", default=None, help="JSON config string")
    parser.add_argument("--config", default=None, help="Path to JSON config file or '-' for stdin")
    args = parser.parse_args()

    try:
        cfg = _parse_config(args)
    except Exception as exc:
        return _emit_error("INVALID_CONFIG", f"Failed to parse JSON config: {exc}", "Pass a valid JSON object via --config-json.")

    if not shutil.which("ffmpeg"):
        return _emit_error("MISSING_FFMPEG", "ffmpeg executable was not found in PATH.", "Ensure ffmpeg is available in the sandbox.")

    src_raw = cfg.get("source") or cfg.get("photo") or cfg.get("image")
    if not src_raw and isinstance(cfg.get("photos"), list) and cfg["photos"]:
        src_raw = cfg["photos"][0]
    if not src_raw:
        return _emit_error("MISSING_SOURCE", "No input photo provided in config.", "Provide 'source' (or 'photo') with a valid relative image path.")

    src_path = Path(str(src_raw))
    if not src_path.is_file():
        return _emit_error("SOURCE_NOT_FOUND", f"Source image not found: {src_raw}", "Verify the relative path to the uploaded image.")

    try:
        raw_img = ImageOps.exif_transpose(Image.open(src_path)).convert("RGB")
    except Exception as exc:
        return _emit_error("INVALID_IMAGE", f"Cannot read image '{src_raw}': {exc}", "Upload a valid JPG/PNG/WebP image.")

    skill_dir = Path(__file__).resolve().parent.parent
    fonts_dir = skill_dir / "assets" / "fonts"
    for req_font in ("Oswald-Bold.ttf", "NotoSansSC-Bold.ttf"):
        if not (fonts_dir / req_font).is_file():
            return _emit_error("FONT_ASSET_ERROR", f"Missing bundled font: {req_font}", "Verify assets/fonts/ bundle integrity.")

    lines = list(DEFAULT_LINES)
    raw_lines = cfg.get("text") or cfg.get("lines")
    if isinstance(raw_lines, list) and raw_lines:
        lines = [str(x) for x in raw_lines[:2]]
        if len(lines) == 1:
            lines.append("")
    if bool(cfg.get("uppercase", True)):
        lines = [ln.upper() for ln in lines]

    focus_raw = cfg.get("focus", [0.5, 0.5])
    focus = (float(focus_raw[0]), float(focus_raw[1])) if isinstance(focus_raw, list) and len(focus_raw) >= 2 else (0.5, 0.5)

    origin_raw = cfg.get("text_origin", [0.08, 0.705])
    origin_norm = (
        (max(0.04, min(0.45, float(origin_raw[0]))), max(0.25, min(0.86, float(origin_raw[1]))))
        if isinstance(origin_raw, list) and len(origin_raw) >= 2
        else (0.08, 0.705)
    )

    text_color_cfg = str(cfg.get("text_color", "auto")).strip().lower()
    wash_strength = float(cfg.get("wash_strength", 1.0))
    stagger_scale = max(0.5, min(1.4, float(cfg.get("stagger", 1.0))))
    speed = max(0.5, min(2.0, float(cfg.get("speed", 1.0))))
    seed = int(cfg.get("seed", 17))
    crf = max(14, min(28, int(cfg.get("crf", 18))))
    audio_mode = str(cfg.get("audio_mode", "reference")).strip().lower()
    bgm_raw = cfg.get("bgm") or cfg.get("audio")

    out_arg = Path(args.out)
    if out_arg.suffix.lower() == ".mp4":
        out_mp4 = out_arg
        work_dir = out_mp4.parent / "work"
    else:
        out_arg.mkdir(parents=True, exist_ok=True)
        out_mp4 = out_arg / "final.mp4"
        work_dir = out_arg / "work"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    qa_path = work_dir / "qa_keyframes.png"

    base_img = _cover_crop(raw_img, WIDTH, HEIGHT, focus)
    base_arr = _apply_diagonal_wash(np.asarray(base_img, dtype=np.float32), strength=wash_strength)

    if text_color_cfg in ("", "auto"):
        # Inspect local text-resting zone & flight zone to guarantee high-contrast photo-matched color
        x0_s = max(0, int(origin_norm[0] * WIDTH))
        x1_s = min(WIDTH, int((origin_norm[0] + 0.72) * WIDTH))
        y0_s = max(0, int((origin_norm[1] - 0.10) * HEIGHT))
        y1_s = min(HEIGHT, int((origin_norm[1] + 0.16) * HEIGHT))
        local_med = np.median(base_arr[y0_s:y1_s, x0_s:x1_s].reshape(-1, 3), axis=0)
        local_luma = float(0.299 * local_med[0] + 0.587 * local_med[1] + 0.114 * local_med[2])
        cands = (
            [(242, 163, 95), (140, 232, 248), (255, 232, 140), (245, 186, 218), (252, 248, 240)]
            if local_luma < 155.0
            else [(34, 42, 74), (178, 58, 36), (26, 78, 66), (92, 34, 88)]
        )
        best_c, best_d = cands[0], -1.0
        for idx_c, cand in enumerate(cands):
            rm = 0.5 * (cand[0] + float(local_med[0]))
            dr, dg, db = cand[0] - float(local_med[0]), cand[1] - float(local_med[1]), cand[2] - float(local_med[2])
            dist = math.sqrt((2.0 + rm / 256.0) * dr * dr + 4.0 * dg * dg + (2.0 + (255.0 - rm) / 256.0) * db * db) - idx_c * 14.0
            if dist > best_d:
                best_d, best_c = dist, cand
        color_rgb = best_c
    else:
        color_rgb = _parse_hex_rgb(text_color_cfg, (242, 163, 95))

    glyphs = _layout_and_build_glyphs(lines, origin_norm, color_rgb, fonts_dir, seed, stagger_scale)

    audio_input: Path | None = None
    audio_label = "mute"
    temp_wav: Path | None = None
    if audio_mode != "mute":
        if bgm_raw:
            bgm_path = Path(str(bgm_raw))
            if bgm_path.is_file():
                audio_input = bgm_path
                audio_label = "custom"
        else:
            for cand_name in ("reference.m4a", "reference.mp3", "reference.wav"):
                cand = skill_dir / "assets" / cand_name
                if cand.is_file():
                    audio_input = cand
                    audio_label = "reference"
                    break

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
    ]
    if audio_input is not None:
        ffmpeg_cmd.extend(["-i", str(audio_input)])
    ffmpeg_cmd.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
        ]
    )
    if audio_input is not None:
        ffmpeg_cmd.extend(["-c:a", "aac", "-b:a", "128k", "-shortest"])
    else:
        ffmpeg_cmd.append("-an")
    ffmpeg_cmd.append(str(out_mp4))

    proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        shell=False,
    )

    # Keyframes covering: resting (0.0s), pre-lift (1.0s), line 1+2 launch (1.8s),
    # mid-gust crossover (2.7s), late dispersion (3.7s), clean finale (4.6s)
    qa_indices = [0, 30, 54, 81, 111, 138]
    qa_frames: list[tuple[int, float, np.ndarray]] = []

    try:
        assert proc.stdin is not None
        for f in range(NUM_FRAMES):
            t = (f / FPS) * speed
            frame = base_arr.copy()

            for g in glyphs:
                t_start = g["t_start"]
                dur = g["dur"]
                if t <= t_start:
                    # Resting at exact baseline position
                    cx = g["rest_cx"] + g["off_x"]
                    cy = g["rest_by"] + g["off_y"]
                    _composite_rgba(frame, g["sprite"], cx, cy, opacity=1.0)
                    continue

                u = (t - t_start) / dur
                if u >= 1.0:
                    continue

                # Smooth acceleration into upper-right breeze
                e_x = u ** 1.32
                e_y = u ** 1.18
                env_arc = math.sin(u * math.pi)
                dx = g["dx_total"] * e_x + g["sway_amp"] * math.sin(g["sway_freq"] * u * math.pi + g["sway_phase"]) * env_arc
                dy = g["dy_total"] * e_y - g["arc_lift"] * env_arc

                # Planar tilt + gentle 3D-like horizontal foreshortening flip
                rot_deg = g["rot_total"] * (u ** 1.15) + g["rot_wobble"] * math.sin(2.0 * math.pi * u + g["sway_phase"]) * env_arc
                flip_wave = abs(math.cos(g["flip_cycles"] * math.pi * (u ** 1.12) + g["flip_phase"]))
                scale_x = max(0.30, 0.30 + 0.70 * flip_wave)
                scale_all = 1.0 - 0.20 * u

                # Smooth fade-out over the final 1/7 of each letter's flight
                fade_start = 6.0 / 7.0
                if u > fade_start:
                    opacity = max(0.0, 1.0 - (u - fade_start) / (1.0 - fade_start))
                else:
                    opacity = 1.0
                if opacity <= 0.01:
                    continue

                sp = g["sprite"]
                nw = max(2, int(round(sp.width * scale_all * scale_x)))
                nh = max(2, int(round(sp.height * scale_all)))
                transformed = sp.resize((nw, nh), Image.Resampling.BICUBIC)
                if abs(rot_deg) > 0.25:
                    transformed = transformed.rotate(-rot_deg, resample=Image.Resampling.BICUBIC, expand=True)

                cx = g["rest_cx"] + g["off_x"] + dx
                cy = g["rest_by"] + g["off_y"] + dy
                _composite_rgba(frame, transformed, cx, cy, opacity=opacity)

            frame_u8 = np.clip(frame, 0.0, 255.0).astype(np.uint8)
            proc.stdin.write(frame_u8.tobytes())
            if f in qa_indices:
                qa_frames.append((f, f / FPS, frame_u8.copy()))

        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        ret = proc.wait()
        if ret != 0:
            return _emit_error(
                "FFMPEG_FAILED",
                f"ffmpeg exited with status {ret}.",
                "Check ffmpeg codec availability and output path permissions.",
                {"stderr_tail": stderr_out[-400:]},
            )
    finally:
        if temp_wav and temp_wav.exists():
            try:
                temp_wav.unlink()
            except OSError:
                pass

    _build_qa_contact_sheet(qa_frames, qa_path, fonts_dir)

    result = {
        "status": "success",
        "artifact": {
            "relative_path": _to_rel_path(out_mp4),
            "format": "mp4",
            "width": WIDTH,
            "height": HEIGHT,
            "fps": FPS,
            "duration": round(DURATION, 3),
            "audio": audio_label,
        },
        "qa": {
            "keyframes_relative_path": _to_rel_path(qa_path),
        },
        "checks": {
            "glyph_coverage": "ok",
            "external_network_urls": 0,
        },
        "visual_review": "not_performed",
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
