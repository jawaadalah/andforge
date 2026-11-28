# AndForge — Design (v1.0.0)

Name: AndForge = And(roid) + Forge. Derived from "AndroidIDE" (keeps the And- root and the
build-an-app purpose) reshaped into a modern, meaningful word: a forge is where apps are made.
GitHub name check 28 Nov 2026: only 2 repos named "andforge", both 0 stars, no known product.

## Why this shape (lessons from AndroidIDE's death)
AndroidIDE died of over-scope: 59 modules, vendored javac + AAPT2 ports, an in-tree Termux fork,
hand-rolled language servers — one core maintainer. AndForge is the opposite bet:
- ONE Python-stdlib engine (0 dependencies) that runs on a PC, in Termux on the phone itself,
  in CI, or inside this agent's VM. No vendored compilers: it drives the real JDK + Android SDK.
- Two build paths, honestly separated:
  * gradle path — full modern projects (AGP 9.5 / Gradle 9.6) via the project's own wrapper.
  * fast path — dependency-free Java projects built with the proven aapt2 -> javac -> d8 ->
    zipalign -> apksigner pipeline (seconds, no Gradle daemon, works offline).
- Intelligence without a language server: a deterministic project indexer + lint rules +
  logcat triage that map errors back to your own classes.
- Every capability is covered by selftest.py, including a real signed-APK build when a
  JDK + SDK are present.

## Modern matrix (researched 28 Nov 2026, developer.android.com AGP 9.5 notes)
AGP 9.5.0 (Oct 2026) | Gradle 9.6.0 | JDK 17 | SDK Build Tools 36.0.0 | max API 37
compileSdk 37, targetSdk 36, minSdk 26 | Kotlin is built into AGP 9 (no kotlin-android plugin)
AndroidIDE froze at AGP 8.5.0 / Gradle 8.6 tooling / Kotlin 1.9.24 — AndForge scaffolds 9.5-era.

## Commands
new, doctor, check (lint AF1xx), index, logcat, build, versions, clean — all with --json.

## v1.1 (28 Nov 2026) — closing the v1.0 gaps, same discipline
Added without new dependencies and without vendoring anything into the repo:
Kotlin fast builds (drives the installed kotlinc 2.4.21), local .jar/.aar
dependencies from app/libs (AAR res/assets/R/jni handled), NDK JNI builds for
arm64-v8a/armeabi-v7a/x86_64 (drives the installed NDK r27c LTS), and a UI
designer (spec -> layout XML, layout -> SVG preview, AF110 reference lint).
Toolchains are detected, never bundled. Selftest grew 38 -> 53 checks, each new
capability proven by a real build (Kotlin APK verified; .so ELF machine =
AArch64 asserted; designer output parsed and previewed).
