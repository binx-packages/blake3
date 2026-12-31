# blake3

The BLAKE3 hash for [BinX](https://github.com/binx-lang/compiler), written in BinX. It says whether data is really what it was, proves who sent a message, makes keys from a key, and uses many cores for large files.

```sh
binx add github.com/binx-packages/blake3
```

```binx
import blake3

fn main() -> ! {
  print(blake3.hash_text("Poutine à Laval").hex())
  // 2988548271d37ab17d23230ff54bb389a4ac377fd6ee5dbb675144ae319115b4

  // A file of any size, without having it in memory.
  print(blake3.hash_file("menu.txt").hex())
}
```

- **The official answers**: every published test vector, and the same hashes as the official C code for 4,558 sizes.
- **Files of any size**: 1.2 GB per second on one core of an Apple M1, 3.8 GB on four. The [table](#speed) also says where the C code is faster.
- **All of BLAKE3's ways**: hash, keyed hash, derived keys, and an output of any length, read from any place.
- **Lists of files** as the program `b3sum` writes them, and a list from a stranger can't reach outside its folder.
- **No C code**, and every line is run by the tests.

## Contents

- [When to use it](#when-to-use-it)
- [When not to use it](#when-not-to-use-it)
- [Hashes](#hashes)
- [Keyed hashes: who sent this?](#keyed-hashes-who-sent-this)
- [Keys from a key](#keys-from-a-key)
- [In pieces](#in-pieces)
- [An output of any length](#an-output-of-any-length)
- [Files, and many cores](#files-and-many-cores)
- [Lists of files](#lists-of-files)
- [What protects you](#what-protects-you)
- [Compared with Rust and Go](#compared-with-rust-and-go)
- [Speed](#speed)
- [Testing](#testing)
- [License](#license)

## When to use it

- To know that a file or a message is the right one, also when somebody could have changed it on purpose: nobody knows how to make two texts with the same hash.
- To name things by what they hold: a cache, a store of files without doubles.
- To sign messages between your own programs, with a [key](#keyed-hashes-who-sent-this).
- To make [one key for each use](#keys-from-a-key) from a single secret.
- Where another program asks for BLAKE3.

## When not to use it

| You want | Use, from the standard library |
|---|---|
| **to store a password** | `crypto.password_hash` and `crypto.password_verify` |
| a key from a password | `crypto.argon2id` |
| a signature that others can check without your key | `crypto.ed25519_sign` |
| the hash that a standard or a webhook asks for | `crypto.sha256`, `crypto.hmac_sha256` |

**Never use BLAKE3 for a password**, with a key or without. It's made to be fast, and so is whoever tries out a billion passwords with it. The password functions are slow on purpose.

**On one core, `crypto.sha256` can be faster.** Many processors have instructions for SHA-256, and BinX uses them: on an Apple M1 it does 2.1 GB per second, and BLAKE3 1.3. BLAKE3 is faster there from two cores up, so for data of more than 2 MB.

For a hash table or a cache's key where no stranger is involved, the package `hash` has hashes that are ten times faster and don't protect anything.

## Hashes

| Function | What it gives |
|---|---|
| `blake3.hash(data: Bytes) -> Hash` | the hash of these bytes |
| `blake3.hash_text(text: String) -> Hash` | the hash of a text, as its bytes in UTF-8 |
| `blake3.hash_file(path: String) -> Hash!` | the hash of a file. It fails when the file can't be read |
| `blake3.from_hex(text: String) -> Hash!` | a hash from its 64 hex digits, small or capital letters. `Invalid` for anything else |
| `blake3.from_bytes(bytes: Bytes) -> Hash!` | a hash from its 32 bytes. `Invalid` for another length |

A `Hash` has 32 bytes:

| Method | What it gives |
|---|---|
| `hash.hex() -> String` | 64 hex digits, in small letters |
| `hash.bytes() -> Bytes` | the 32 bytes |
| `hash.equals(other: Hash) -> Bool` | are they the same? |

```binx
let expected = blake3.from_hex("6437b3ac38465133ffb63b75273a8db548c558465d79db03fd359c6cd5bd9d85")
print("{blake3.hash_text("abc").equals(expected)}")     // true
```

**Compare with `equals`, not with `==`.** `==` stops at the first byte that differs, and with a keyed hash somebody who measures that time can find the right one byte by byte. `equals` always takes the same time.

## Keyed hashes: who sent this?

With a key of 32 bytes, only who has the key can make the hash, or check it. Send it along with a message, and the other side knows that it comes from you and that nobody changed it. It does the work of HMAC, for programs that share a key.

```binx
let key = blake3.key(stored)                        // 32 bytes, from where you keep your secrets
let message = "table 4, 27.50".to_bytes()
let tag = blake3.keyed_hash(key, message).hex()     // send it with the message

// On the other side.
let received = blake3.from_hex(tag)
if not blake3.keyed_hash(key, message).equals(received) {
  return Invalid("the message was changed")
}
```

It doesn't hide the message, and it doesn't say when it was sent: somebody can send the same one again. Put a number or a time in it when that matters.

| Function | What it gives |
|---|---|
| `blake3.new_key() -> Key` | a new key that nobody can guess |
| `blake3.key(bytes: Bytes) -> Key!` | a key from its 32 bytes. `Invalid` for another length |
| `key.bytes() -> Bytes` | the 32 bytes, to keep in a safe place |
| `blake3.keyed_hash(key: Key, data: Bytes) -> Hash` | the hash with this key |

A `Key` shows as `[hidden]` in logs and dumps, and can't be put in a text or in JSON.

## Keys from a key

Never use one key for two things. Keep one secret, and make a key for each use:

```binx
let cookies = blake3.derive_key("montreal-cafe 2026-12-31 session cookies", secret)
let links = blake3.derive_key("montreal-cafe 2026-12-31 download links", secret)
```

| Function | What it gives |
|---|---|
| `blake3.derive_key(context: String, material: Bytes) -> Key` | the key for this use. The same two values always give the same key |
| `blake3.key_hasher(context: String) -> Hasher` | the same in pieces, or for a key of another length, with `output()` |

- **The context is written in your program**: the program's name, a date, and what the key is for. A text from outside doesn't compile there, because who chooses the context chooses the key.
- **The material is already hard to guess**: a key, or what a key exchange gave. Never a password.

## In pieces

A hasher takes data as it comes. It keeps up to 64 KB and a few hashes, whatever the size of the data.

```binx
var h = blake3.hasher()
h.add_text("Montréal, ")
h.add_text("Québec")
print(h.hash().hex())     // 770ffb7132134a63ca4240290aab1cacc1b504836d0c66d085588ccc7c8dfef5
print("{h.count()}")      // 18
```

| Function | What it gives |
|---|---|
| `blake3.hasher() -> Hasher` | a hasher without a key |
| `blake3.keyed_hasher(key: Key) -> Hasher` | one with a key |
| `blake3.key_hasher(context: String) -> Hasher` | one that [makes keys](#keys-from-a-key) |

| Method | What it does |
|---|---|
| `h.add(data: Bytes)`, `h.add_text(text: String)` | adds a piece, of any size |
| `h.add_file(path: String) -> !` | adds what's in a file |
| `h.hash() -> Hash` | the hash of all the data so far. You can add more after it |
| `h.output() -> Output` | an [output of any length](#an-output-of-any-length) |
| `h.count() -> Int` | how many bytes were added |
| `h.reset()` | starts again, with the same key |
| `h.on_cores(count: Int) -> Hasher` | the same hasher with [this many cores](#files-and-many-cores) |

`var other = h` makes a copy that goes its own way: for many texts that start the same.

## An output of any length

A hash has 32 bytes. When you need 64, or a million, take them from the output. The first 32 are the hash.

```binx
var output = h.output()
let first = output.read(64)            // bytes 0 to 63
let next = output.read(16)             // bytes 64 to 79
let same = output.part(64, 16)         // the same 16, without the ones before
```

| Method | What it does |
|---|---|
| `output.read(count: Int) -> Bytes` | the next `count` bytes |
| `output.part(from: Int, count: Int) -> Bytes` | `count` bytes from byte `from` on, wherever `read` is |
| `output.seek(place: Int)`, `output.position() -> Int` | where the next `read` starts |

A place or a count below 0 stops the program. More bytes don't make a hash safer: 32 are enough against everybody.

## Files, and many cores

`hash_file` and `add_file` read 1 MB at a time for each core. A `.gz` file is hashed as it is on the disk.

From 2 MB up, a file or a piece of data is hashed on **half of the cores** that your program may use, so the rest of it goes on:

```binx
var h = blake3.hasher().on_cores(8)
h.add_file("backup.tar")
```

| `on_cores` | Uses |
|---|---|
| `0`, what it is at first | half of the cores |
| `1` | only the running process |
| `8` | up to 8, never more than there are |

The number of cores never changes the hash. `process.share_cores(2)` before the call is respected: the package never takes more than the process may use, and works at that process's priority. The more cores, the more memory for data that's already in memory: up to 1 MB is copied for each.

A file that's replaced or cut while several processes read it fails with `Unavailable`, and never gives the hash of a mix. A file that's written over in place gives a hash of what was read, as with every program.

## Lists of files

`b3sum` writes a line for each file, with its hash and its name. This package makes and checks the same lists.

```binx
let folder = blake3.Folder("releases")
fs.write("BLAKE3SUMS", folder.list(["menu.txt", "photos/terrace.jpg"]))

// Later, or on another computer.
let answers = folder.check(fs.read("BLAKE3SUMS"))
for answer in answers {
  print(answer.text())                 // menu.txt: OK
}
if not blake3.all_same(answers) {
  return Invalid("some files changed")
}
```

| Function | What it gives |
|---|---|
| `folder.list(names: List[String]) -> String!` | the list. It fails at the first file that can't be read |
| `folder.check(list: String) -> List[Checked]!` | an answer for each line, in the same order. It fails when the list itself is wrong |
| `folder.read(list: String) -> List[Line]!` | the lines, without reading any file: `line.name` and `line.hash` |
| `blake3.all_same(answers: List[Checked]) -> Bool` | is every file the right one? `false` when there are none |

An answer has `name`, `state`, `reason` and `text()`, a line for a person:

| `state` | Its text | What it means |
|---|---|---|
| `blake3.Same` | `"OK"` | the file is the one that was hashed |
| `blake3.Different` | `"FAILED"` | it isn't |
| `blake3.Unreadable` | `"FAILED open or read"` | it isn't there, or can't be read |
| `blake3.Refused` | `"REFUSED"` | the name leads out of the folder, or to something that isn't a file |

The settings of a `Folder`:

| Setting | At first | What it does |
|---|---|---|
| `style` | `blake3.Plain` | `blake3.Tagged` writes `BLAKE3 (menu.txt) = 6437...`. `check` reads both |
| `cores` | `0` | as in [`on_cores`](#files-and-many-cores) |
| `most_bytes` | 16 MB | the longest list that's read |
| `most_files` | 100,000 | the most lines in a list |

[examples/sums.bx](examples/sums.bx) is a small program that makes and checks a list.

## What protects you

A list of hashes often comes from the same place as the files, and that place can be hostile. Without you doing anything:

- **A name can't leave the folder.** `/etc/passwd`, `../notes.txt` and a link that leads outside are `Refused`, and the file isn't read. For files elsewhere, make a `Folder` there.
- **Only files are read.** A pipe or a device could keep your program waiting for ever: `Refused`.
- **One wrong line stops the whole check**, and so does an empty list. Half a list never passes for a whole one.
- **A list has a size**: `most_bytes` and `most_files` keep a stranger from filling your memory. Raise them when your own lists are longer. A file that the list names a thousand times is read once.
- **A name can't play tricks on a terminal**: `answer.text()` writes control characters as `\x1b`. `answer.name` is the name as it is.
- **Secrets don't show**: keys, hashers and outputs are hidden in logs and dumps.
- **A wrong hash's text isn't repeated** in the message of the failure.

What it can't do: when somebody can change the folder *while* you check it, they can also change a file right after. Check files in a folder that only you can write to. And a list proves nothing by itself when a stranger wrote it: get it from somewhere you trust, or sign it.

The package reads files, so your `binx.json` allows it `files`.

## Compared with Rust and Go

| | This package | Rust `blake3` | Go `lukechampine.com/blake3` | Go `zeebo/blake3` |
|---|---|---|---|---|
| Hash, keyed hash, derived key | ✓ | ✓ | ✓ | ✓ |
| Output of any length, from any place | ✓ | ✓ | ✓ | ✓ |
| In pieces, start again, a copy | ✓ | ✓ | ✓ | ✓ |
| How many bytes so far | ✓ | ✓ | | |
| Hex, both ways | ✓ | ✓ | with another package | with another package |
| Comparison in constant time | ✓ | ✓ | with another package | with another package |
| Files | ✓ | ✓ | as a reader | as a reader |
| Many cores | ✓, half of them by default | ✓, when asked | ✓ | |
| Lists of files | ✓ | the program `b3sum` | | |
| Verified streaming (Bao) | | another crate | ✓ | |

**What isn't here:**

- **Verified streaming** (Bao): checking a part of a file before all of it is there. It's a format of its own, beside the hash.
- The crate's `hazmat` module, for programs that build such a tree themselves.
- Reading a file through the system's memory (`mmap`). Each core reads its own part instead.

## Speed

On an Apple M1, December 2026, beside the official C code (BLAKE3 1.8.2, as it is in LLVM's library), which uses one core. `bench/run.sh` runs the programs in turns, three times, and keeps the best run of each. In a run, each time is the middle one of five. All of them give the same hashes. Other programs were running on that computer.

| | BinX | BinX, tuned | C |
|---|---|---|---|
| 64 bytes | 154 ns | 152 ns | **110 ns** |
| 64 bytes, with a key | 183 ns | 182 ns | **109 ns** |
| 1 KB | 1,421 ns | **1,416 ns** | 1,659 ns |
| 64 KB | 1.27 GB/s | 1.27 GB/s | **1.77 GB/s** |
| 1 MB, 100 bytes at a time | **1.05 GB/s** | **1.05 GB/s** | 0.58 GB/s |
| 1 MB of output | **0.77 GB/s** | 0.76 GB/s | 0.66 GB/s |
| 16 MB, one core | 1.29 GB/s | 1.28 GB/s | **1.78 GB/s** |
| 16 MB, half of the cores (4) | **4.1 GB/s** | 3.6 GB/s | - |
| 16 MB, 8 cores | **4.4 GB/s** | 4.1 GB/s | - |
| A file of 512 MB, one core | 1.17 GB/s | 1.17 GB/s | **1.57 GB/s** |
| A file of 512 MB, half of the cores (4) | **3.8 GB/s** | 3.7 GB/s | - |
| A file of 512 MB, 8 cores | 4.9 GB/s | **5.0 GB/s** | - |

- **BinX** has every check on. **BinX, tuned** is built with `--no-preempt`, and gains nothing.
- **Don't build with `--unchecked` for this package**: large data then takes about 1.7 times as long. The checks are what tells LLVM that it can hash four chunks at once.
- **Large data on one core has about 73% of the C code's speed.** Both hash four chunks at once with the processor's vectors. The C code does it with instructions chosen by hand. In BinX, LLVM finds them in a loop written for it.
- **For 64 bytes the C code is 1.4 times faster.**
- **On Intel and AMD** the same code is built for AVX2 too, with eight chunks at once. That was not measured.
- **Rust and Go were not measured**: their packages weren't on that computer. The programs are in `bench/rust` and `bench/go`, and `bench/run.sh go rust` downloads the packages and adds them to the table.

## Testing

```sh
./test.sh
```

runs the tests and requires every line of the package to run.

- `tests/vectors_test.bx`: the official test vectors, all 35 sizes, the three ways and 131 bytes of output for each, at once and in pieces.
- `tests/paper_test.bx`: BLAKE3 a second time, written as plainly as in its paper, and compared for sizes around every border, random sizes, random pieces and far places of the output.
- `tests/lists_test.bx`: lists, and what a hostile one tries.
- `tests/api_test.bx`: everything else, also a file that's replaced while several processes read it.
- `interop/against_c.py` compares with the official C code, when LLVM is installed.

## License

[Apache License 2.0](LICENSE). BLAKE3 is by Jack O'Connor, Jean-Philippe Aumasson, Samuel Neves and Zooko Wilcox-O'Hearn: see [NOTICE](NOTICE).
