"""Fetch and prepare the CLIP ViT-B/32 ONNX files in backend/models/ (about 345 MB on disk).

    python -m scripts.download_models

Source: https://huggingface.co/Xenova/clip-vit-base-patch32 (MIT-licensed OpenAI CLIP weights,
exported to ONNX).

- Text tower: the full-precision export. It only runs once, to build the cached label embeddings,
  and the 8-bit export loses ~22 points of zero-shot accuracy.
- Vision tower (runs per request): the full-precision export (352 MB) is downloaded, quantised here
  with onnxruntime's dynamic quantisation (signed int8 weights, per-channel, **reduce_range**; ~15 s),
  and then deleted. About 2.3x faster on a VNNI CPU than the 8-bit export Xenova publishes, with the
  same accuracy. reduce_range (7-bit weights) is required: without it, uint8 x int8 products saturate
  on x86 CPUs without VNNI (e.g. AVX2-only servers) and the model outputs garbage. That happened on
  Render on 2026-11-26 (see experiments/reports/2026-11-26_vision-hotfix.md). Quantisation is
  deterministic for a given onnx/onnxruntime version; the printed SHA-256 can be compared with
  `vision_sha256` in artifacts/recognizer.json.

Safe to re-run; finished files are checked and skipped.
"""
from __future__ import annotations

import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path

from app.config import get_settings

# Pinned to one commit, so a change on Hugging Face can't change this app. Every file is also checked
# against its SHA-256. To upgrade: change REVISION and the hashes, then re-fit (experiments/run.py).
REVISION = "6b7c523703ae26e39be4b03774966f8571c7f523"
BASE = f"https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/{REVISION}/"
FILES = {
    "text_model.onnx": ("onnx/text_model.onnx", "3f6571f5bad13a97c469c1622e1cfc4d9aef78b79fdbfcff804ca357bfada8cc"),
    "tokenizer.json": ("tokenizer.json", "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd"),
}
VISION = "vision_model_int8.onnx"
VISION_FP32 = ("onnx/vision_model.onnx", "fd6e1402a588279d1723c7534d4bcba5bc0b14b47dfab0e46f8c47b8270d7d40")
# what quantise_vision() produces with the pinned onnx and onnxruntime versions
VISION_SHA256 = "167c5642b6126bb89a733bbe0edd84dff5e25f174d2b572cb6306432b108f047"


class ChecksumError(RuntimeError):
    pass


def verify(path: Path, sha256: str) -> None:
    got = file_sha256(path)
    if got != sha256:
        raise ChecksumError(f"{path.name}: SHA-256 is {got[:16]}..., expected {sha256[:16]}...")


def download(url: str, dest: Path, sha256: str) -> None:
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "NutriSnap/1.0 model-downloader"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done, last = 0, -1
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            pct = int(done * 10 / total) if total else -1
            if pct != last:  # one line per 10%, so CI logs stay short
                print(f"  {dest.name}: {done / 1e6:6.1f} / {total / 1e6:.1f} MB", flush=True)
                last = pct
    try:
        verify(tmp, sha256)
    except ChecksumError:
        tmp.unlink()  # never leave a wrong file where the app could load it
        raise
    shutil.move(tmp, dest)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def quantize(src: Path, dest: Path) -> None:
    """The one place the vision model's quantisation settings live (experiments reuse it)."""
    from onnxruntime.quantization import QuantType, quantize_dynamic
    # reduce_range: 7-bit weights, so uint8 x int8 multiply-adds cannot saturate on CPUs without VNNI.
    quantize_dynamic(str(src), str(dest), weight_type=QuantType.QInt8, per_channel=True, reduce_range=True)


def quantise_vision(out: Path) -> None:
    fp32 = out / "vision_model_fp32.onnx"
    if not fp32.exists():
        print("downloading the fp32 vision model (deleted after quantisation)")
        download(BASE + VISION_FP32[0], fp32, VISION_FP32[1])
    print("quantising the vision model (int8, per-channel, reduce_range)")
    tmp = out / (VISION + ".part")
    quantize(fp32, tmp)
    shutil.move(tmp, out / VISION)
    fp32.unlink()


def main() -> int:
    out = get_settings().model_dir
    out.mkdir(parents=True, exist_ok=True)
    try:
        for name, (remote, sha256) in FILES.items():
            dest = out / name
            if dest.exists() and dest.stat().st_size > 0:
                verify(dest, sha256)
                print(f"  {name}: already there, checksum ok")
                continue
            print(f"downloading {name}")
            download(BASE + remote, dest, sha256)
        if (out / VISION).exists():
            print(f"  {VISION}: already there")
        else:
            quantise_vision(out)
        verify(out / VISION, VISION_SHA256)
    except Exception as e:  # noqa: BLE001
        print(f"failed: {e}")
        return 1
    print(f"  {VISION} sha256 {VISION_SHA256[:16]} ok")
    print(f"models ready in {out}. The label-embedding cache is built on first start (~15 s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
