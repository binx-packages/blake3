#!/usr/bin/env python3
"""Compares the package with the official C code of BLAKE3, which LLVM's library
has under other names. Nothing is downloaded.

    cd interop && python3 against_c.py [path of libLLVM]
"""
import ctypes
import subprocess
import sys

lib = ctypes.CDLL(sys.argv[1] if len(sys.argv) > 1 else "/opt/homebrew/opt/llvm/lib/libLLVM.dylib")
lib.llvm_blake3_version.restype = ctypes.c_char_p
for name in ("init", "init_keyed", "init_derive_key", "update", "finalize_seek"):
    getattr(lib, "llvm_blake3_hasher_" + name).restype = None

x, out = 2026, bytearray()
for _ in range(6_000_000):
    x = (x * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
    out.append(x >> 56)
data = bytes(out)


def c(kind, extra, size, seek=0, count=32):
    h = ctypes.create_string_buffer(4096)
    getattr(lib, "llvm_blake3_hasher_" + kind)(h, *extra)
    lib.llvm_blake3_hasher_update(h, data, ctypes.c_size_t(size))
    answer = ctypes.create_string_buffer(count)
    lib.llvm_blake3_hasher_finalize_seek(h, ctypes.c_uint64(seek), answer, ctypes.c_size_t(count))
    return answer.raw.hex()


lines = subprocess.run(["binx", "run", "answers.bx"], check=True, capture_output=True, text=True).stdout.split("\n")
compared = 0
for line in lines:
    parts = line.split(" ")
    if len(parts) != 5 or not parts[0].isdigit():
        continue
    size = int(parts[0])
    right = [c("init", [], size), c("init_keyed", [data[:32]], size),
             c("init_derive_key", [b"montreal-cafe 2026-12-31 interop"], size),
             c("init", [], size, size * 1_000_003, 100)]
    if parts[1:] != right:
        sys.exit(f"{size} bytes: the package says {parts[1:]}, and C {right}")
    compared += 1
if compared != 4558:
    sys.exit(f"only {compared} sizes were compared")
print(f"{compared} sizes, 4 answers each: the same as BLAKE3 {lib.llvm_blake3_version().decode()} in C")
