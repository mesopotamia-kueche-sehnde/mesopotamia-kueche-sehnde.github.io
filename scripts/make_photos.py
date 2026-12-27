#!/usr/bin/env python3
"""Make small, fast versions of all photos in images/ and list them in photos.json.

Runs by itself on GitHub when a photo is added, replaced or deleted in images/ (see .github/workflows/photos.yml).
  images/small/<name>.webp  small photo for the menu list
  images/large/<name>.webp  only if the original is very big: version for the enlarged view
The originals are never changed.
"""
import hashlib, io, json, pathlib, sys
from PIL import Image, ImageCms, ImageOps

SRC = pathlib.Path("images")
SMALL, LARGE, LIST = SRC / "small", SRC / "large", pathlib.Path("photos.json")
SMALL_WIDTH = 400                     # menu list (shown at up to 190 px, sharp on phones)
WIDE = {"Mesopotamia.jpeg": 970}      # big pictures of the page itself
SKIP = {"og-image.jpg", "Scotsman_Logo.jpeg"}
LARGE_LIMIT, LARGE_SIZE = 350 * 1024, 1400
TYPES = {".jpg", ".jpeg", ".png", ".webp"}


def load(path):
    im = ImageOps.exif_transpose(Image.open(path))      # phone photos: turn upright
    icc = im.info.get("icc_profile")
    im = im.convert("RGB")
    if icc:
        try:
            im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"))
        except Exception:
            pass
    return im


def save(im, path, size, quality):
    im = im.copy()
    im.thumbnail(size, Image.LANCZOS)
    im.info.pop("icc_profile", None)
    path.parent.mkdir(exist_ok=True)
    im.save(path, "WEBP", quality=quality, method=6)


def main():
    old = json.loads(LIST.read_text(encoding="utf-8")) if LIST.exists() else {}
    out, keep = {}, set()
    for f in sorted(SRC.iterdir()):
        if not f.is_file() or f.suffix.lower() not in TYPES or f.name in SKIP:
            continue
        digest = hashlib.sha1(f.read_bytes()).hexdigest()[:10]
        small, large = SMALL / (f.name + ".webp"), LARGE / (f.name + ".webp")
        big = f.stat().st_size > LARGE_LIMIT and f.name not in WIDE
        if old.get(f.name, {}).get("id") != digest or not small.exists() or (big and not large.exists()):
            try:
                im = load(f)
            except Exception as e:
                print("SKIPPED %s: %s" % (f.name, e))
                continue
            save(im, small, (WIDE.get(f.name, SMALL_WIDTH), 4000), 76)
            if big:
                save(im, large, (LARGE_SIZE, LARGE_SIZE), 82)
            out[f.name] = {"w": im.width, "h": im.height, "id": digest}
            print("made %s: %d KB -> %d KB" % (f.name, f.stat().st_size // 1024, small.stat().st_size // 1024))
        else:
            out[f.name] = {k: old[f.name][k] for k in ("w", "h", "id")}
        keep.add(small)
        if big:
            out[f.name]["large"] = 1
            keep.add(large)
    for d in (SMALL, LARGE):
        for f in d.glob("*.webp") if d.exists() else []:
            if f not in keep:
                f.unlink()
    LIST.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("photos.json: %d photos" % len(out))


if __name__ == "__main__":
    sys.exit(main())
