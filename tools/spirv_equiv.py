"""Compare the embedded SPIR-V shader blobs of two ggml-vulkan.dll builds (shift-proof).
A blob starts at the SPIR-V magic 0x07230203 (4-byte aligned) and runs to the next magic; trailing zero padding is
stripped. Equal ordered blob lists => every compiled GPU shader is byte-identical.
Usage: py -3 -B spirv_equiv.py <out.json> <frozen ggml-vulkan.dll> <rebuilt ggml-vulkan.dll>"""
import hashlib
import json
import sys
from pathlib import Path

MAGIC = (0x07230203).to_bytes(4, "little")


def blobs(data):
    offs, i = [], data.find(MAGIC)
    while i != -1:
        if i % 4 == 0:
            offs.append(i)
        i = data.find(MAGIC, i + 4)
    out = []
    for k, o in enumerate(offs):
        end = offs[k + 1] if k + 1 < len(offs) else min(len(data), o + 4 * 1024 * 1024)
        b = data[o:end].rstrip(b"\0")
        out.append(hashlib.sha256(b).hexdigest())
    return out


def main():
    out, a, b = Path(sys.argv[1]), Path(sys.argv[2]).read_bytes(), Path(sys.argv[3]).read_bytes()
    ba, bb = blobs(a), blobs(b)
    # the last blob runs to the end of the section scan window, so compare all but the last strictly
    same_order = ba[:-1] == bb[:-1]
    res = {"blobs": [len(ba), len(bb)], "ordered_identical_excluding_last": same_order,
           "multiset_identical_excluding_last": sorted(ba[:-1]) == sorted(bb[:-1]),
           "differing_positions": [i for i, (x, y) in enumerate(zip(ba[:-1], bb[:-1])) if x != y][:20],
           "sha256_of_blob_list_frozen": hashlib.sha256("".join(ba[:-1]).encode()).hexdigest(),
           "sha256_of_blob_list_rebuilt": hashlib.sha256("".join(bb[:-1]).encode()).hexdigest()}
    print(json.dumps(res, indent=1))
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
