#!/usr/bin/env python3
"""AndForge selftest - every check must pass. Run: python3 selftest.py"""
import json, subprocess, sys, tempfile, zipfile
from pathlib import Path

HERE = Path(__file__).parent
AF = [sys.executable, str(HERE / "andforge.py")]
PASS = FAIL = 0

def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print(f"PASS {name}")
    else:
        FAIL += 1; print(f"FAIL {name} {extra}")

def cli(*args):
    p = subprocess.run(AF + list(args), capture_output=True, text=True, timeout=900)
    return p

def cli_json(*args):
    p = cli(*args, "--json")
    try:
        return p, json.loads(p.stdout)
    except Exception:
        return p, {}

def main():
    import andforge
    check("version", andforge.VERSION == "1.0.0")
    check("matrix-modern", andforge.MATRIX["agp"] == "9.5.0" and andforge.MATRIX["gradle"] == "9.6.0"
          and andforge.MATRIX["compile_sdk"] == 37 and andforge.MATRIX["target_sdk"] == 36)
    check("matrix-beats-androidide", andforge.MATRIX["agp"] > andforge.ANDROIDIDE_FROZEN["agp"])

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        # --- scaffold (java)
        proj = td / "hello"
        p, r = cli_json("new", str(proj), "--name", "hello", "--package", "com.example.hello")
        check("new-java-ok", p.returncode == 0 and (proj / "app/build.gradle.kts").is_file())
        check("new-modern-agp", 'version "9.5.0"' in (proj / "build.gradle.kts").read_text())
        check("new-gradle-9.6", "gradle-9.6.0-bin.zip" in (proj / "gradle/wrapper/gradle-wrapper.properties").read_text())
        check("new-compileSdk37", "compileSdk = 37" in (proj / "app/build.gradle.kts").read_text())
        check("new-targetSdk36", "targetSdk = 36" in (proj / "app/build.gradle.kts").read_text())
        check("new-namespace", 'namespace = "com.example.hello"' in (proj / "app/build.gradle.kts").read_text())
        check("new-no-kotlin-plugin", "kotlin-android" not in (proj / "app/build.gradle.kts").read_text())
        import xml.etree.ElementTree as ET
        try:
            ET.parse(proj / "app/src/main/AndroidManifest.xml"); ok = True
        except Exception:
            ok = False
        check("new-manifest-valid-xml", ok)
        # --- scaffold (kotlin)
        projk = td / "hellokt"
        p, r = cli_json("new", str(projk), "--name", "hellokt", "--package", "com.example.hellokt", "--lang", "kotlin")
        check("new-kotlin-ok", p.returncode == 0 and list(projk.rglob("MainActivity.kt")))
        # --- invalid package rejected
        p = cli("new", str(td / "bad"), "--name", "bad", "--package", "Not A Package")
        check("new-bad-package-rejected", p.returncode != 0)
        # --- non-empty dest rejected
        p = cli("new", str(proj), "--name", "hello", "--package", "com.example.hello")
        check("new-nonempty-rejected", p.returncode != 0)

        # --- lint: clean project passes
        p, r = cli_json("check", str(proj))
        check("lint-clean-0-errors", r.get("errors") == 0, str(r))
        check("lint-launcher-detected", r.get("launcher_activity") is True)
        # --- lint: seeded problems caught
        bad = td / "badproj"
        (bad / "app/src/main/java/com/example/bad").mkdir(parents=True)
        (bad / "app/src/main/AndroidManifest.xml").write_text(
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android">'
            '<application android:label="Bad"><activity android:name=".MainActivity" android:exported="true"/></application></manifest>')
        (bad / "app/src/main/java/com/example/bad/MainActivity.java").write_text("package com.example.bad; class MainActivity {}")
        (bad / "app/build.gradle.kts").write_text(
            'android { namespace = "com.example.bad"\n compileSdk = 34\n defaultConfig { targetSdk = 30 } }\n'
            'plugins { id("org.jetbrains.kotlin.android") }')
        p, r = cli_json("check", str(bad))
        codes = {i["code"] for i in r["issues"]}
        check("lint-AF102-no-launcher", "AF102" in codes, str(codes))
        check("lint-AF103-targetSdk", "AF103" in codes)
        check("lint-AF104-compileSdk", "AF104" in codes)
        check("lint-AF108-kotlin-plugin", "AF108" in codes)
        check("lint-exit1-on-error", cli("check", str(bad)).returncode == 1)
        # --- lint: missing manifest
        empty = td / "empty"; empty.mkdir()
        p, r = cli_json("check", str(empty))
        check("lint-AF101-no-manifest", any(i["code"] == "AF101" for i in r["issues"]))

        # --- index
        p, r = cli_json("index", str(proj))
        names = {c["name"] for c in r["classes"]}
        check("index-finds-MainActivity", "MainActivity" in names, str(names))
        check("index-finds-onCreate", any(m["name"] == "onCreate" for m in r["methods"]))
        check("index-activity", r["activities"] and "MainActivity" in r["activities"][0])
        check("index-loc-positive", r["loc"] > 10)

        # --- logcat
        log = td / "log.txt"
        log.write_text(
            "11-28 10:00:00.000  1000  1000 I MyApp: started\n"
            "11-28 10:00:01.000  1000  1000 E AndroidRuntime: FATAL EXCEPTION: main\n"
            "11-28 10:00:01.100  1000  1000 E AndroidRuntime:     at com.example.hello.MainActivity.onCreate(MainActivity.java:12)\n"
            "11-28 10:00:02.000  1000  1000 W MyApp: slow frame\n"
            "not a logcat line\n")
        p, r = cli_json("logcat", str(log), "--project", str(proj))
        check("logcat-levels", r["levels"].get("E") == 2 and r["levels"].get("I") == 1, str(r["levels"]))
        check("logcat-errors", r["error_count"] == 2)
        check("logcat-frame", r["crash_frames"] and r["crash_frames"][0]["line"] == 12)
        check("logcat-source-hint", r["source_hints"] and "MainActivity.java" in r["source_hints"][0]["project_file"], str(r["source_hints"]))

        # --- doctor
        p, r = cli_json("doctor")
        ids = {c["id"] for c in r["checks"]}
        check("doctor-structure", {"python", "jdk", "sdk", "build_tools"} <= ids)

        # --- versions
        p, r = cli_json("versions")
        check("versions-json", r["modern_matrix"]["agp"] == "9.5.0")

        # --- real fast build (needs JDK + SDK in this environment)
        doc = andforge.doctor()
        if doc["fast_build_ready"]:
            p, r = cli_json("build", str(proj))
            apk = Path(r.get("apk", ""))
            check("build-apk-exists", apk.is_file() and apk.stat().st_size > 5000, str(r)[:300])
            check("build-signed-verified", r.get("signed_and_verified") is True)
            if apk.is_file():
                with zipfile.ZipFile(apk) as z:
                    names = z.namelist()
                check("build-has-dex", "classes.dex" in names)
                check("build-has-manifest", "AndroidManifest.xml" in names)
            steps = {s["step"] for s in r.get("steps", [])}
            check("build-all-steps", {"aapt2-compile", "aapt2-link", "javac", "d8", "zipalign", "apksigner-sign"} <= steps, str(steps))
            # clean removes build dir but keeps sources
            p, r = cli_json("clean", str(proj))
            check("clean-works", r["removed_build_dir"] and not (proj / "build/andforge").exists()
                  and (proj / "app/build.gradle.kts").is_file())
        else:
            check("build-apk-exists", False, "fast_build_ready=False in this environment")

    print(f"\n{PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0

if __name__ == "__main__":
    sys.exit(main())
