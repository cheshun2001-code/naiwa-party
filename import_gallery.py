"""Convert local copies of the optional gallery sources to Naiwa Party assets."""

import argparse
from pathlib import Path

from PIL import Image


def grouped_frames(source, layout):
    groups = {}
    if layout == "studio":
        for directory in ("animation_detailed", "funny_detailed"):
            for frame in (source / "assets" / directory).glob("*.png"):
                motion, separator, index = frame.stem.rpartition("_")
                if separator and index.isdigit():
                    groups.setdefault(motion, []).append(frame)
    else:
        root = source / "assets"
        if layout == "classic":
            root /= "animations"
        for folder in root.iterdir():
            if not folder.is_dir():
                continue
            frames = [
                frame for frame in folder.glob("*.png")
                if frame.stem.removeprefix("frame_").isdigit()
            ]
            if frames:
                groups[folder.name] = frames
    return groups


def import_frames(source, layout, destination):
    groups = grouped_frames(source, layout)
    if not groups:
        raise SystemExit(f"未找到 {layout} 动画帧，请检查源码目录：{source}")
    for motion, frames in sorted(groups.items()):
        folder = destination / layout / motion
        folder.mkdir(parents=True, exist_ok=True)
        stride = max(1, (len(frames) + 23) // 24)
        for index, frame in enumerate(sorted(frames)[::stride]):
            with Image.open(frame) as original:
                image = original.convert("RGBA")
                image.thumbnail((420, 420), Image.Resampling.LANCZOS)
                image.save(folder / f"{index:03}.webp", quality=90, method=2)
        print(f"{layout}/{motion}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    layouts = ("studio", "desktop", "classic")
    for layout in layouts:
        parser.add_argument(f"--{layout}", type=Path)
    parser.add_argument(
        "--output", type=Path,
        default=Path(__file__).resolve().parent / "naiwa-gallery-assets",
    )
    args = parser.parse_args()
    if not any(getattr(args, layout) for layout in layouts):
        parser.error("至少指定一个本地素材仓库。")
    for layout in layouts:
        source = getattr(args, layout)
        if source is not None:
            if not (source / "assets").is_dir():
                parser.error(f"找不到素材目录：{source / 'assets'}")
            import_frames(source, layout, args.output)


if __name__ == "__main__":
    main()
