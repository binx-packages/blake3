#!/bin/sh
# The README's speed table: the programs in turns, three times, and the best run
# of each. A file of 512 MB is made in data/ and removed at the end.
#
#   ./run.sh              BinX, and the official C code when LLVM is installed
#   ./run.sh go rust      with Go and Rust too: their packages are downloaded
set -eu
cd "$(dirname "$0")"

mkdir -p data/runs
trap 'rm -rf data/large data/runs' EXIT
head -c 536870912 /dev/urandom > data/large

programs="binx tuned"
binx build bench.bx -o data/bench-binx >&2
binx build --no-preempt bench.bx -o data/bench-tuned >&2

llvm="${LLVM:-/opt/homebrew/opt/llvm}"
if [ -f "$llvm/include/llvm-c/blake3.h" ]; then
  cc -O2 -I"$llvm/include" c/bench.c -L"$llvm/lib" -lLLVM -Wl,-rpath,"$llvm/lib" -o data/bench-c
  programs="$programs c"
fi

for extra in "$@"; do
  case "$extra" in
    go)
      (cd go && go build -mod=mod -o ../data/bench-go .)
      programs="$programs luke zeebo" ;;
    rust)
      (cd rust && cargo build --release --quiet --target-dir ../data/target)
      programs="$programs rust" ;;
  esac
done

for turn in 1 2 3; do
  for p in $programs; do
    case "$p" in
      luke | zeebo) data/bench-go "$p" data/large > "data/runs/$p.$turn" ;;
      rust) data/target/release/bench-rust data/large > "data/runs/$p.$turn" ;;
      *) "data/bench-$p" data/large > "data/runs/$p.$turn" ;;
    esac
  done
done
python3 -I table.py data/runs $programs
