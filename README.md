<div align="center">
  <img src="assets/logo.png?v=1" width="280" alt="AndForge logo">
  <h1>AndForge</h1>
  <p><b>The lean, modern Android IDE engine — scaffold, check, analyze and build real APKs from a phone, a terminal, or anywhere Python runs.</b></p>
  <p>
    <img src="https://img.shields.io/badge/version-1.2.0-0A1931?style=for-the-badge&labelColor=FF7A00" alt="version">
    <img src="https://img.shields.io/badge/python-3.9+-0A1931?style=for-the-badge&labelColor=FF7A00" alt="python">
    <img src="https://img.shields.io/badge/license-MIT-0A1931?style=for-the-badge&labelColor=FF7A00" alt="license">
    <img src="https://img.shields.io/badge/By-Kontenlaris_Studio-0A1931?style=for-the-badge&labelColor=FF7A00" alt="by">
  </p>
</div>

## Why AndForge exists

AndroidIDE proved you can build real, Gradle-based Android apps on an Android
device — then it was archived in October 2024, frozen at AGP 8.5 / Kotlin 1.9,
after growing to **59 modules** with vendored compilers, a ported AAPT2 and an
in-tree Termux fork maintained essentially by one person.

AndForge is the same idea, rebuilt with the opposite discipline:

- **One engine, zero dependencies.** A single Python-stdlib core that runs on a
  PC, in Termux on the phone itself, in CI, or inside an AI agent's sandbox.
  No vendored compilers — it drives the real JDK and Android SDK you already have.
- **Modern by default.** Scaffolds target the current toolchain matrix
  (researched Nov 2026 from the official AGP 9.5 release notes), not 2024's.
- **Two honest build paths.** Gradle for full projects, and a fast direct
  pipeline for dependency-free apps that produces a signed APK in seconds.
- **Intelligence without a language server.** A deterministic project indexer,
  lint rules and logcat triage that map crash frames back to your own files.
- **Kotlin, dependencies, native — in the fast path too (v1.1).** kotlinc builds,
  local `.jar`/`.aar` libraries from `app/libs`, JNI C/C++ compiled per ABI with
  the NDK, and a UI designer that generates layouts and renders SVG previews.
- **Proven, not promised.** The selftest builds a real, signed, verified APK.

## Modern matrix (vs. where AndroidIDE froze)

| | AndForge 1.0 | AndroidIDE (archived) |
|---|---|---|
| Android Gradle Plugin | **9.5.0** | 8.5.0 |
| Gradle | **9.6.0** | 8.6 (tooling) |
| JDK | **17** | 11 / 17 |
| compileSdk / targetSdk | **37 / 36** | — / — |
| Kotlin | **built into AGP 9** | 1.9.24 (LSP never finished) |
| SDK Build Tools | **36.0.0** | — |
| Modules / dependencies | **1 file / 0 deps** | 59 modules |

## Commands

```bash
python3 andforge.py new myapp --name myapp --package com.example.myapp   # scaffold (java|kotlin)
python3 andforge.py doctor                                               # is this machine/phone ready?
python3 andforge.py check myapp                                          # lint: AF101–AF109
python3 andforge.py index myapp                                          # classes, methods, activities, LOC
python3 andforge.py logcat logcat.txt --project myapp                    # triage + source hints
python3 andforge.py build myapp                                          # fast path -> signed APK (Java, Kotlin, deps, JNI)
python3 andforge.py design myapp --spec ui.json --out-name activity_main  # UI designer: generate a layout
python3 andforge.py design myapp --layout activity_main                   # UI designer: SVG preview + ref check
python3 andforge.py build myapp --gradle                                 # full Gradle build
python3 andforge.py versions                                             # the modern matrix, as JSON
python3 andforge.py clean myapp                                          # remove build/ safely
```

Every command supports `--json` for scripting and agents.

### The fast build path

AndForge runs the direct pipeline —
`aapt2 compile → aapt2 link → javac/kotlinc → d8 → zipalign → apksigner` —
with the newest installed platform/build-tools, an auto-generated debug
keystore, and `apksigner verify` on the result. Modern manifests carry no
`package` attribute (the Gradle namespace does), so the linker works on a
temporary manifest copy with the namespace and version injected; your files
are never modified. Demo: a signed Java APK in **5.6 s** — see [DEMO.md](DEMO.md).

Since v1.1 the fast path also handles:

- **Kotlin** projects via the real `kotlinc` (stdlib dexed in automatically).
- **Local dependencies**: every `.jar` and `.aar` in `app/libs/` — AAR resources
  are compiled and linked, library R packages generated, assets merged, and
  bundled `jni/` .so files packaged.
- **Native code**: C/C++ under `app/src/main/jni/` (or `cpp/`) is compiled with
  the NDK for `arm64-v8a`, `armeabi-v7a` and `x86_64` and packaged page-aligned.
  Name the library in `jni/andforge-native.json` (`{"lib": "hello"}`).

### Lint rules (deterministic, AF1xx)

Missing/unparsable manifest, no launcher activity, targetSdk/compileSdk below
the modern floor, missing namespace, outdated AGP, outdated Gradle wrapper,
legacy `kotlin-android` plugin (AGP 9 has Kotlin built in), missing sources,
and (v1.1) broken `@string`/`@color`/`@drawable` references in layouts (AF110).


## Android app

The IDE also ships as a real Android app — source in [`android-app/`](android-app/),
APK attached to the v1.2.0 release. Pure Android framework, zero dependencies,
fully offline, no permissions: project manager with in-app scaffolding (same
templates and matrix as the engine), a syntax-highlighting editor, the AF101–AF110
lint running on-device, a project indexer, a layout designer with native preview,
and project ZIP export to `Download/AndForge`. It builds with the manual
aapt2 → javac → d8 → zipalign → apksigner pipeline (`android-app/build.sh`) —
57,853 bytes, package `id.andforge.app`, minSdk 26 / targetSdk 34.
Compiling the final APK still happens through the engine (Termux/terminal),
exactly like AndroidIDE's separate build-tools model; the app prepares
everything and carries the commands.

## Quick start

```bash
git clone https://github.com/jawaadalah/andforge
cd andforge
python3 selftest.py        # 53 checks, incl. real signed-APK builds (Java, Kotlin, deps, JNI)
python3 andforge.py doctor
python3 andforge.py new hello --name hello --package com.example.hello
python3 andforge.py build hello
```

Requirements: Python 3.9+, JDK 17+, an Android SDK (platform + build-tools).
On a phone: install Termux + Python + OpenJDK 17 + the SDK, then run the same
commands — that is the whole point.

## Layout

```
andforge.py    the engine (scaffold, doctor, lint, index, logcat, build, design, clean)
selftest.py    53 checks, including real signed-APK builds (Java/Kotlin/deps/JNI)
DESIGN.md      name rationale + the anti-over-scope design
DEMO.md        a real recorded run (scaffold -> lint -> build -> verify)
examples/hello a complete scaffolded project, ready to build
assets/logo.png
```

## Honest limitations

- The fast path resolves **local** dependencies (`app/libs/*.jar|*.aar`).
  Downloading remote Maven dependencies is what the Gradle path is for
  (it needs network, like any Gradle build).
- The UI designer generates layouts from a declarative spec and renders a
  schematic SVG preview with reference validation — it is not a pixel-perfect
  renderer and not a drag-and-drop canvas.
- A cold `kotlinc` run is slow (tens of seconds; it is a full compiler with no
  daemon here). Java fast builds stay in the seconds range.
- The Gradle path requires the modern matrix (AGP 9.5 needs Gradle 9.6+,
  JDK 17); `doctor` and `check` tell you exactly what is missing.

## License

MIT. AndForge is original code, inspired by the *idea* of AndroidIDE
(GPL-3.0, archived) — no code is copied from it.
