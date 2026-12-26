"""Check the silent MJPEG AVI emitted by shanxing.py."""
import io
import struct
import sys
from pathlib import Path

from PIL import Image


def check(path):
    data = Path(path).read_bytes()

    def require(condition, what):
        if not condition:
            raise ValueError(f"Invalid {what}")

    require(data[:4] == b"RIFF" and data[8:12] == b"AVI ", "container")
    require(struct.unpack_from("<I", data, 4)[0] == len(data)-8, "size")
    require(data[108:116] == b"vidsMJPG", "codec")
    require(struct.unpack_from("<II", data, 128) == (1, 15), "fps")
    require(struct.unpack_from("<I", data, 48)[0] == 450, "frame count")
    require(struct.unpack_from("<I", data, 56)[0] == 1, "stream count")
    movi = data.index(b"movi")
    pos = movi + 4
    index = len(data) - 450*16
    require(data[index-8:index-4] == b"idx1", "index")
    for i in range(450):
        tag, size = struct.unpack_from("<4sI", data, pos)
        entry = struct.unpack_from("<4sIII", data, index + i*16)
        require(tag == b"00dc" and entry == (tag, 16, pos-movi, size), f"offset {i}")
        with Image.open(io.BytesIO(data[pos+8:pos+8+size])) as frame:
            frame.load()
            require(frame.size == (320, 480) and frame.format == "JPEG"
                    and not frame.info.get("progressive"), f"frame {i}")
        pos += 8 + size + size % 2
    require(pos == index-8, "movie length")
    print("OK: 450 frames, 320x480, 15 fps, 30 s, silent MJPEG")


if __name__ == "__main__":
    check(sys.argv[1])
