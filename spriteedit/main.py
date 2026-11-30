"""SpriteEdit entry point: GUI by default, command line conversion when asked."""

from __future__ import annotations

import os
import sys

CLI_COMMANDS = {
    "sprite2png": "png",
    "sprite2bmp": "bmp",
    "sprite2gif": "gif",
    "sprite2tiff": "tiff",
    "sprite2jpg": "jpg",
}


def _convert_sprites(files, extension: str) -> int:
    import d2rsprite as sp

    converted = 0
    for path in files:
        try:
            image, _info = sp.read_sprite(path)
            target = os.path.splitext(path)[0] + "." + extension
            if extension in ("jpg", "jpeg"):
                image.convert("RGB").save(target, quality=95)
            elif extension == "gif":
                image.convert("RGBA").save(target)
            elif extension == "bmp":
                image.convert("RGBA").save(target)
            else:
                image.save(target)
            converted += 1
        except Exception as exc:  # noqa: BLE001
            print(f"Unable to open {path}: {exc}")
    return converted


def _convert_images(files) -> int:
    import d2rsprite as sp
    from PIL import Image

    converted = 0
    for path in files:
        try:
            image = Image.open(path).convert("RGBA")
            sp.write_sprite(os.path.splitext(path)[0] + ".sprite", image, 1)
            converted += 1
        except Exception as exc:  # noqa: BLE001
            print(f"Unable to open {path}: {exc}")
    return converted


def main() -> None:
    args = sys.argv[1:]
    if args and args[0] in CLI_COMMANDS:
        files = args[1:]
        if not files:
            print("Please specify sprite(s)")
            return
        total = _convert_sprites(files, CLI_COMMANDS[args[0]])
        print(f"Converted {total} images")
        return
    if args and args[0] == "img2sprite":
        files = args[1:]
        if not files:
            print("Please specify image(s)")
            return
        total = _convert_images(files)
        print(f"Converted {total} images")
        return

    initial = args[0] if args and os.path.isfile(args[0]) else None
    from gui import run

    run(initial)


if __name__ == "__main__":
    main()
