# AndForge — Real Demo (run 28 Nov 2026, this machine)

Environment: JDK 17 (Temurin), Android SDK platform android-34, build-tools 34.0.0
(the fast path auto-detects the newest installed platform/build-tools; the
scaffolded project itself targets the modern matrix: AGP 9.5 / Gradle 9.6 /
compileSdk 37 / targetSdk 36 for the Gradle path).

## 1. Scaffold a modern project
```
$ andforge new examples/hello --name hello --package com.andforge.hello
Created hello (com.andforge.hello, java) at examples/hello - 12 files, AGP 9.5.0 / Gradle 9.6.0
```

## 2. Lint it
```
$ andforge check examples/hello
No issues found.
```

## 3. Index it
```
$ andforge index examples/hello
{'files': 1, 'classes': 1, 'methods': 1} loc=18 activities=['.MainActivity']
```

## 4. Build a real APK — fast path, no Gradle daemon
```
$ time andforge build examples/hello --out build-demo/hello-debug.apk
APK: build-demo/hello-debug.apk (12691 bytes) verified=True
real 0m5.611s
```
Pipeline steps, all green: aapt2-compile -> aapt2-link -> javac -> d8 -> zipalign -> apksigner-sign.
Modern manifests carry no `package` attribute (the Gradle namespace does), so the
builder links against a temporary manifest copy with the namespace + version
injected — the project's own manifest is never modified.

## 5. Verify the APK independently
```
$ apksigner verify --print-certs hello-debug.apk
Signer #1 certificate DN: CN=AndForge Debug, O=AndForge, C=ID

$ aapt2 dump badging hello-debug.apk
package: name='com.andforge.hello' versionCode='1' versionName='1.0'
application-label:'Hello'
launchable-activity: name='com.andforge.hello.MainActivity'
```

## 6. Selftest
```
$ python3 selftest.py
38 passed, 0 failed
```
(includes the same real signed-APK build, seeded lint failures AF101–AF108,
logcat crash-frame -> source-file hints, and scaffold checks for both
Java and Kotlin projects.)
