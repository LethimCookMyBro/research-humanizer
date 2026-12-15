"""Read bounded PNG scanlines without opening external resources or decoding ancillary text."""

from __future__ import annotations

import math
import struct
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def _chunks(data):
    if not data.startswith(SIGNATURE):
        raise ValueError("expected a PNG")
    pos = len(SIGNATURE)
    for _ in range(8192):
        if len(data) < pos + 12:
            raise ValueError("truncated PNG")
        length, tag = struct.unpack_from(">I4s", data, pos)
        end = pos + length + 8
        if end + 4 > len(data) or zlib.crc32(data[pos + 4 : end]) != struct.unpack_from(">I", data, end)[0]:
            raise ValueError("PNG length or CRC mismatch")
        payload = data[pos + 8 : end]
        pos = end + 4
        if tag == b"IEND":
            if payload or pos != len(data):
                raise ValueError("invalid PNG end")
            return
        yield tag, payload
    raise ValueError("too many PNG chunks")


def _reconstruct(scan, before, channels, kind):
    if kind == 0:
        return
    if kind not in (1, 2, 3, 4):
        raise ValueError("unsupported PNG scanline filter")
    for i in range(len(scan)):
        left = scan[i - channels] if i >= channels else 0
        up = before[i]
        if kind == 1:
            p = left
        elif kind == 2:
            p = up
        elif kind == 3:
            p = (left + up) // 2
        else:
            diag = before[i - channels] if i >= channels else 0
            a, b, c = abs(up - diag), abs(left - diag), abs(up + left - 2 * diag)
            p = left if a <= b and a <= c else up if b <= c else diag
        scan[i] = (scan[i] + p) & 255


def _tone(scan, pos, nch, palette):
    if palette is not None:
        idx = scan[pos]
        if idx >= len(palette):
            raise ValueError("PNG palette index out of range")
        return palette[idx]
    if nch <= 2:
        gray = scan[pos]
    else:
        gray = (54 * scan[pos] + 183 * scan[pos + 1] + 19 * scan[pos + 2]) >> 8
    alpha = scan[pos + nch - 1] if nch in (2, 4) else 255
    return 255 - (255 - gray) * alpha // 255


def _measure(raw, w, h, nch, palette):
    stride = w * nch + 1
    before = bytearray(stride - 1)
    step = math.ceil(math.sqrt(w * h / 250_000))
    low, high, tv, second = 255, 0, 0, 0
    previous = penultimate = None
    for y in range(h):
        offset = y * stride
        scan = bytearray(raw[offset + 1 : offset + stride])
        _reconstruct(scan, before, nch, raw[offset])
        before = scan
        if y % step:
            continue
        tones = [_tone(scan, x * nch, nch, palette) for x in range(0, w, step)]
        low, high = min(low, min(tones)), max(high, max(tones))
        for i in range(1, len(tones)):
            tv += abs(tones[i] - tones[i - 1])
            if i > 1:
                second += abs(tones[i] - 2 * tones[i - 1] + tones[i - 2])
        if previous is not None:
            tv += sum(abs(a - b) for a, b in zip(tones, previous, strict=True))
            if penultimate is not None:
                second += sum(
                    abs(a - 2 * b + c) for a, b, c in zip(tones, previous, penultimate, strict=True)
                )
        penultimate, previous = previous, tones
    return dict(sample_step=step, tone_range=high - low, edge_ratio=round(second / tv, 4) if tv else 0)


def inspect_png(data, note):
    chunks = _chunks(data)
    first, header = next(chunks, (None, b""))
    if first != b"IHDR" or len(header) != 13:
        raise ValueError("missing PNG header")
    w, h, depth, color, comp, flt, interlace = struct.unpack(">2I5B", header)
    if (
        not w
        or not h
        or w > 100000
        or h > 100000
        or comp
        or flt
        or color not in CHANNELS
        or interlace > 1
        or depth not in (1, 2, 4, 8, 16)
    ):
        raise ValueError("invalid PNG header")
    compressed, pal, alpha, multi = bytearray(), b"", b"", False
    for tag, payload in chunks:
        if tag == b"IDAT":
            compressed.extend(payload)
        elif tag == b"PLTE":
            if pal or not 0 < len(payload) <= 768 or len(payload) % 3:
                raise ValueError("invalid PNG palette")
            pal = payload
        elif tag == b"tRNS":
            alpha = payload
        elif tag == b"acTL":
            multi = True
        elif tag[:1].isupper():
            raise ValueError("unexpected PNG chunk")
    if not compressed or (color == 3 and not pal):
        raise ValueError("missing PNG data")
    result = dict(width=w, height=h, format="png", pixels="not_checked")
    if depth != 8 or interlace or multi or (alpha and color != 3) or w * h > 8_000_000:
        note(
            "VISUAL_PIXELS_UNCHECKED",
            "Only the PNG dimensions were checked.",
            "Use a single noninterlaced 8-bit PNG up to 8 MP without a color key, or inspect manually.",
        )
        return result
    palette = None
    if color == 3:
        palette = [
            _tone(pal[i : i + 3] + alpha[i // 3 : i // 3 + 1].ljust(1, b"\xff"), 0, 4, None)
            for i in range(0, len(pal), 3)
        ]
    nch = CHANNELS[color]
    expected = (nch * w + 1) * h
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(compressed, expected + 1)
    except zlib.error as exc:
        raise ValueError("PNG decompression failed") from exc
    if len(raw) != expected or not decoder.eof or decoder.unused_data:
        raise ValueError("PNG payload does not match declared dimensions")
    result.update(_measure(raw, w, h, nch, palette), pixels="sampled")
    if result["tone_range"] < 50:
        note(
            "VISUAL_LOW_CONTRAST",
            "Little light/dark separation on white.",
            "Inspect the source and grayscale export. Preserve measured intensities.",
        )
    elif w >= 3 and h >= 3 and result["edge_ratio"] < 0.25:
        note(
            "VISUAL_SOFT_EDGES",
            "Sampled intensity transitions are mostly gradual.",
            "Check for blur or resizing at print scale; smooth data may be intentional.",
        )
    return result
