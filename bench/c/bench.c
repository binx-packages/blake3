/*
  bench.c: the same work as bench.bx with the official C code of BLAKE3. It's in
  LLVM's library, under other names, so no download is needed when LLVM is there.
  That code uses one core.
*/
#include <llvm-c/blake3.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static uint8_t *all;
static uint8_t *buffer;
static const char *path;
static size_t size;

static double now(void) { return (double)clock_gettime_nsec_np(CLOCK_UPTIME_RAW); }

static uint32_t first(const uint8_t *b) {
  return b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24;
}

static uint32_t end_of(llvm_blake3_hasher *h) {
  uint8_t out[32];
  llvm_blake3_hasher_finalize(h, out, 32);
  return first(out);
}

static uint32_t hash(void) {
  llvm_blake3_hasher h;
  llvm_blake3_hasher_init(&h);
  llvm_blake3_hasher_update(&h, size > 65536 ? all : all + 4096, size);
  return end_of(&h);
}

static uint32_t keyed(void) {
  llvm_blake3_hasher h;
  llvm_blake3_hasher_init_keyed(&h, all);
  llvm_blake3_hasher_update(&h, all + 4096, 64);
  return end_of(&h);
}

static uint32_t pieces(void) {
  llvm_blake3_hasher h;
  llvm_blake3_hasher_init(&h);
  for (int i = 0; i < 10485; i++) llvm_blake3_hasher_update(&h, all + i * 100, 100);
  return end_of(&h);
}

static uint32_t output(void) {
  llvm_blake3_hasher h;
  llvm_blake3_hasher_init(&h);
  llvm_blake3_hasher_update(&h, all + 4096, 64);
  llvm_blake3_hasher_finalize(&h, buffer, 1048576);
  return first(buffer + 1048572);
}

static uint32_t file(void) {
  llvm_blake3_hasher h;
  llvm_blake3_hasher_init(&h);
  FILE *f = fopen(path, "rb");
  if (!f) exit(1);
  size_t n;
  while ((n = fread(buffer, 1, 1048576, f)) > 0) llvm_blake3_hasher_update(&h, buffer, n);
  fclose(f);
  return end_of(&h);
}

static int order(const void *a, const void *b) {
  double x = *(const double *)a, y = *(const double *)b;
  return x < y ? -1 : x > y;
}

static void measure(const char *name, uint32_t (*f)(void)) {
  long calls = 1;
  uint32_t answer = 0;
  for (;; calls *= 2) {
    double t = now();
    for (long i = 0; i < calls; i++) answer = f();
    if (now() - t >= 4e7) break;
  }
  double times[5];
  for (int turn = 0; turn < 5; turn++) {
    double t = now();
    for (long i = 0; i < calls; i++) answer = f();
    times[turn] = (now() - t) / calls;
  }
  qsort(times, 5, sizeof(double), order);
  printf("%s %.2f %u\n", name, times[2], answer);
}

int main(int argc, char **argv) {
  if (argc < 2) return 1;
  path = argv[1];
  all = malloc(16777216);
  buffer = malloc(1048576);
  uint64_t x = 2026;
  for (int i = 0; i < 16777216; i++) {
    x = x * 6364136223846793005u + 1442695040888963407u;
    all[i] = x >> 56;
  }

  size = 64;
  measure("hash-64", hash);
  size = 1024;
  measure("hash-1024", hash);
  size = 65536;
  measure("hash-65536", hash);
  measure("keyed-64", keyed);
  measure("pieces-1048500", pieces);
  measure("output-1048576", output);
  size = 16777216;
  measure("hash-16777216-one", hash);
  measure("file-536870912-one", file);
  return 0;
}
