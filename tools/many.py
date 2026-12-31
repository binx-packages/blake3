#!/usr/bin/env python3
"""Writes core/chunks.bx and core/pairs.bx: the 7 rounds of BLAKE3 written out, for many
inputs side by side.

    python3 tools/many.py

The rounds can't be a loop there: a loop inside the loop over the lanes would bring the
bounds checks back, and then the processor's vectors aren't used (see core/chunks.bx).
"""
import os
import subprocess

# How the 16 words of a block change places between two rounds (the paper, table 2).
MOVES = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8]

# The columns, then the diagonals.
FOURS = [(0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15),
         (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)]

# The first half of the constants, which every block starts with.
START = ["0x6A09E667", "0xBB67AE85", "0x3C6EF372", "0xA54FF53A"]

# Bytes of a row: 4 for each of 64 lanes. `next` has rows 1 to 8, and `state` rows 11 to
# 18: with the same places in both, their four bytes aren't read as one number.
ROW = 256
NEXT, STATE = 1, 11

SMALL = '''
import math

// The lowest 32 bits.
@inline
private fn low(x: Int) -> Int {
  math.rotate_left32(x, 0)
}

// The lowest 32 bits, turned to the left by `by` places.
@inline
private fn turn(x: Int, by: Int) -> Int {
  math.rotate_left32(x, by)
}
'''

CHUNKS = '''/*
  chunks.bx: up to 64 chunks of 1,024 bytes side by side. This is where the time
  goes when the data is large.

  Written by tools/many.py: change that, not this.

  The same step is done for several chunks (lanes) at once, so the loop over the
  lanes is the innermost one and has no other loop in it. LLVM then does 4 lanes
  with each instruction. It only does so when all of this holds, and
  bench/run.sh shows it at once when it doesn't:

    - Nothing in that loop is read or written 8 bytes at a time: that would
      leave room for 2 lanes. A List[Int] has 8 bytes for each number, so the
      lanes are in a List[Byte], 4 bytes for each word, lowest first.
    - Those 4 bytes become one read of 4 only when their number is used once.
      `^ zero` is that use. `zero` is always 0, which LLVM can't know.
    - `low` keeps a number to 32 bits in a way that LLVM sees through.
    - How many lanes there are is only known while the program runs. With a
      number written here, the loop is unrolled and the vectors are lost. The
      1,024 has to be a number written here.
    - On Intel and AMD, BinX makes a second version of a loop with a
      `multiply_add` in it, for processors that have the instruction. Those also
      have AVX2, and that version does 8 lanes with each instruction. It's what
      `wide` is for, which is always 0.
    - `& 127` says that there are few lanes, so that no place in the data is
      calculated with an overflow.
    - The checks are on. LLVM learns from them where the data ends, and without
      that it gives up. `@checked` asks for them in a program built with
      `--unchecked` too, which BinX doesn't obey yet in a loop like this one.
*/
''' + SMALL + '''
/*
  The hashes (chaining values) of `groups` times `lanes` chunks, 32 bytes for
  each, one after the other. `lanes` is 1 to 64.

  `data` starts with the first chunk, whose number is `counter`. `key` has 8
  words, and `flags` the ones that every block has.
*/
@checked
fn chunks(data: Bytes, lanes: Int, groups: Int, key: List[Int], counter: Int, flags: Int) -> List[Byte] {
  let zero = data.len() >> 62
  var out: List[Byte] = List.filled(groups * lanes * 32, 0)
  var state: List[Byte] = List.filled(%d, 0)
  var next: List[Byte] = List.filled(%d, 0)
  var group = 0

  for rec in data.records(1024 * lanes) {
    if group == groups {
      break
    }
    let count = lanes & 127
    let number = counter +%% group *%% lanes

    for l in 0..count {
START    }

    for b in 0..16 {
      let wide = 1.0.multiply_add(1.0, 0.0) > 2.0 ? 1 : 0
      let marks = wide | flags | (b == 0 ? 1 : b == 15 ? 2 : 0)

      for l in 0..count {
COPY      }

      for l in 0..count {
''' % ((STATE + 8) * ROW, (NEXT + 8) * ROW)

PAIRS = '''/*
  pairs.bx: the hashes of up to 64 pairs of hashes side by side, for the tree
  above the chunks.

  Written by tools/many.py: change that, not this. core/chunks.bx says why it's
  written this way.
*/
''' + SMALL + '''
/*
  The hash (chaining value) of each pair of hashes in `data`, 32 bytes for each,
  one after the other. Only whole groups of `lanes` pairs (1 to 64) are read, and
  what's left at the end isn't looked at.
*/
@checked
fn pairs(data: Bytes, lanes: Int, key: List[Int], flags: Int) -> List[Byte] {
  let groups = data.len() / (64 * lanes)
  var out: List[Byte] = List.filled(groups * lanes * 32, 0)
  var next: List[Byte] = List.filled(%d, 0)
  var group = 0
KEY
  for rec in data.records(64 * lanes) {
    let wide = 1.0.multiply_add(1.0, 0.0) > 2.0 ? 1 : 0
    let marks = wide | flags
    let count = lanes & 127

    for l in 0..count {
''' % ((NEXT + 8) * ROW)


def rounds(put):
    m = list(range(16))
    for r in range(7):
        put("")
        put(f"// Round {r + 1}.")
        for i, (a, b, c, d) in enumerate(FOURS):
            for x, one, two in ((m[2 * i], 16, 20), (m[2 * i + 1], 24, 25)):
                put(f"s{a} = low(s{a} +% s{b} +% m{x})")
                put(f"s{d} = turn(s{d} ^ s{a}, {one})")
                put(f"s{c} = low(s{c} +% s{d})")
                put(f"s{b} = turn(s{b} ^ s{c}, {two})")
        m = [m[p] for p in MOVES]
    put("")
    for i in range(8):
        put(f"let r{i} = s{i} ^ s{i + 8}")
        for k in range(4):
            put(f"next[l * 4 + {(NEXT + i) * ROW + k}] = (r{i} >> {8 * k}) & 255")


# From one row for each word to one hash after the other.
def turned(put):
    put("    // From one row for each word to one hash after the other.")
    put("    let first = group * lanes * 32")
    put("    for l in 0..count {")
    for i in range(8):
        for k in range(4):
            put(f"      out[first + l * 32 + {4 * i + k}] = next[l * 4 + {(NEXT + i) * ROW + k}]")
    put("    }\n    group += 1\n  }\n  out\n}")


def chunks():
    each = [(i, k) for i in range(8) for k in range(4)]
    begin = "".join(f"next[l * 4 + {(NEXT + i) * ROW + k}] = (key[{i}] >> {8 * k}) & 255\n" for i, k in each)
    copy = "".join(f"state[l * 4 + {(STATE + i) * ROW + k}] = next[l * 4 + {(NEXT + i) * ROW + k}]\n" for i, k in each)
    out = [CHUNKS.replace("START", begin).replace("COPY", copy)]

    for i in range(16):
        out.append(f"let m{i} = rec.uint32_le(l * 1024 + b * 64 + {4 * i})")
    out.append("")
    for i in range(8):
        at = [f"state[l * 4 + {(STATE + i) * ROW + k}]" for k in range(4)]
        out.append(f"var s{i} = low(({at[0]} | ({at[1]} << 8) | ({at[2]} << 16) | ({at[3]} << 24)) ^ zero)")
    for i, v in enumerate(START + ["low(number +% l)", "low((number +% l) >> 32)", "64", "marks"]):
        out.append(f"var s{8 + i} = {v}")
    rounds(out.append)
    out.append("}\n}\n")
    turned(out.append)
    return "\n".join(out)


def pairs():
    out = [PAIRS.replace("KEY", "".join(f"let k{i} = key[{i}]\n" for i in range(8)))]
    for i in range(16):
        out.append(f"let m{i} = rec.uint32_le(l * 64 + {4 * i})")
    out.append("")
    for i in range(8):
        out.append(f"var s{i} = k{i}")
    for i, v in enumerate(START + ["0", "0", "64", "marks"]):
        out.append(f"var s{8 + i} = {v}")
    rounds(out.append)
    out.append("}\n")
    turned(out.append)
    return "\n".join(out)


core = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "core")
for name, text in (("chunks", chunks()), ("pairs", pairs())):
    path = os.path.join(core, name + ".bx")
    with open(path, "w") as f:
        f.write(text + "\n")
    subprocess.run(["binx", "fmt", path], check=True)
