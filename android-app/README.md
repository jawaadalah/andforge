# AndForge App (Android)

The AndForge IDE as a real Android app — the companion app of this repo,
built from the source in this folder. Pure Android framework, zero dependencies,
fully offline, no permissions.

## Features
- **Projects**: create modern scaffolds in-app (Java or Kotlin) with the same
  templates and matrix as the engine — AGP 9.5.0, Gradle 9.6.0, compileSdk 37,
  targetSdk 36, minSdk 26. A sample `hello` project is seeded on first run.
- **Files**: browse the project tree, create files/folders, long-press to delete.
- **Editor**: monospace editor with line numbers and live syntax highlighting
  (Java/Kotlin/XML), save, and share-as-text.
- **Check**: the engine's deterministic lint, AF101–AF110, running on-device.
- **Index**: files/classes/methods/LOC and activities; tap a class to open it.
- **Designer**: generate `activity_main.xml` from a simple form, and preview any
  layout rendered natively from its XML (LinearLayout/TextView/Button/EditText).
- **Export**: project ZIP to `Download/AndForge` (MediaStore, no permission).
- **Info**: modern matrix + device info + the engine commands for building the
  APK in Termux.

## Build (no Gradle)
`./build.sh` — the proven manual pipeline (aapt2 → javac → d8 → zipalign →
apksigner) using JDK 17 + Android SDK platform 34 / build-tools 34.
Output: `andforge v1.0.0.apk` (57,853 bytes, verified).

Package: `id.andforge.app`, versionName 1.0.0, minSdk 26, targetSdk 34.
