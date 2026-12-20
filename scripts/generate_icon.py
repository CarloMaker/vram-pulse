"""Generate the multi-resolution Cyber-HUD Neon icon for VRAM Pulse."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


def draw_icon(size: int = 512) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")

    pad = int(size * 0.04)
    radius = int(size * 0.21)
    # Obsidian rounded squircle
    d.rounded_rectangle(
        (pad, pad, size - pad, size - pad),
        radius=radius,
        fill=(6, 11, 22, 255),
        outline=(0, 240, 255, 190),
        width=max(2, int(size * 0.025)),
    )

    # Outer subtle dashed tick glow ring
    ring_pad = int(size * 0.16)
    ring_box = (ring_pad, ring_pad, size - ring_pad, size - ring_pad)
    ring_w = max(3, int(size * 0.095))
    d.arc(ring_box, start=0, end=360, fill=(24, 42, 68, 255), width=ring_w)

    # Segmented Neon Cyber-HUD arc (cyan + emerald + purple)
    d.arc(ring_box, start=-90, end=70, fill=(0, 240, 255, 255), width=ring_w)
    d.arc(ring_box, start=82, end=170, fill=(0, 255, 156, 255), width=ring_w)
    d.arc(ring_box, start=182, end=235, fill=(168, 85, 247, 255), width=ring_w)

    # Inner pulsing telemetry core drawn on a separate layer for true RGBA compositing
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    cx = cy = size // 2
    pulse_r = int(size * 0.13)
    od.ellipse(
        (cx - pulse_r, cy - pulse_r, cx + pulse_r, cy + pulse_r),
        fill=(0, 240, 255, 58),
        outline=(0, 240, 255, 255),
        width=max(2, int(size * 0.018)),
    )
    core_r = int(size * 0.055)
    od.ellipse((cx - core_r, cy - core_r, cx + core_r, cy + core_r), fill=(0, 255, 156, 255))

    return Image.alpha_composite(img, overlay)


def main() -> int:
    out_dir = Path(__file__).resolve().parent.parent / "assets"
    out_dir.mkdir(parents=True, exist_ok=True)
    master = draw_icon(512)
    master.save(out_dir / "vram-pulse.png")
    master.save(
        out_dir / "vram-pulse.ico",
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)],
    )
    print(f"Generated {out_dir / 'vram-pulse.ico'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
