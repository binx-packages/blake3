# Contributing to blake3

Thanks for helping! This package has the BLAKE3 hash, with its keyed hash, its derived keys and its output of any length, and the lists of files of `b3sum`.

## Reporting a problem or an idea

Questions and open-ended ideas go to the [discussions board](https://github.com/orgs/binx-lang/discussions), shared by every BinX repository. For a bug or a concrete change, use the issue forms: they ask for what's needed to act on it (the bytes, the hash you expected and who gives it, `binx --version`, your system). Search the issues first; it may already be there. A security problem (a list that reaches outside its folder, a secret that shows) goes to GitHub's private [Report a vulnerability](https://github.com/binx-packages/blake3/security/advisories/new) form, never a public issue.

## Pull requests

Every change comes with a test, and `./test.sh` passes: it runs the tests and requires every line of the package to run. The calculation is in `core/`, what people call in `hashing/` and `lists/`, and `blake3.bx` says which names they see. `core/chunks.bx` and `core/pairs.bx` are written by `tools/many.py`: change that, and run it. Format with `binx fmt`, and say what changed in the README.

A change in `core/` comes with the table of `bench/run.sh` before and after. A small change there can lose the processor's vectors without any error: the speed for 64 KB then falls by a third or more. `interop/against_c.py` compares thousands of sizes with the official C code, when LLVM is installed.

For anything bigger than a fix, open an issue first. One pull request per change.

Everything else (how to behave, what makes a good change) is in the [BinX contributing guide](https://github.com/binx-lang/compiler/blob/main/CONTRIBUTING.md).

## License of contributions

This repository is licensed under the [Apache License, Version 2.0](LICENSE). By sending a pull request, you agree that your contribution is licensed the same way (section 5 of the license), including its patent grant. Only send code you wrote yourself, or code whose license allows it.
