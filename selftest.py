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
    check("version", andforge.VERSION == "1.1.0")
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


        # ================= v1.1: Kotlin fast build =================
        doc2 = andforge.doctor()
        if andforge.find_kotlinc():
            pk, rk = cli_json("build", str(projk))
            apkk = Path(rk.get("apk", ""))
            check("v11-kotlin-build", apkk.is_file() and rk.get("signed_and_verified") is True, str(rk)[:200])
            check("v11-kotlin-lang-detected", rk.get("languages", {}).get("kotlin") == 1)
        else:
            check("v11-kotlin-build", False, "kotlinc not found")

        # ================= v1.1: local deps (.jar + .aar) =================
        import subprocess as sp, zipfile as zf
        env_java = andforge._java_major()
        projd = td / "withdeps"
        cli("new", str(projd), "--name", "withdeps", "--package", "com.example.withdeps")
        libs = projd / "app/libs"; libs.mkdir(parents=True, exist_ok=True)
        libsrc = td / "libsrc"; (libsrc / "com/example/lib").mkdir(parents=True)
        (libsrc / "com/example/lib/Greeter.java").write_text(
            "package com.example.lib; public class Greeter { public static String hello() { return \"hi\"; } }")
        (libsrc / "com/example/lib/AarGreeter.java").write_text(
            "package com.example.aarlib; public class AarGreeter { public static String yo() { return \"yo\"; } }")
        javac = sp.run(["which", "javac"], capture_output=True, text=True).stdout.strip()
        sp.run([javac, "-d", str(libsrc / "out"), str(libsrc / "com/example/lib/Greeter.java")], check=True)
        sp.run([javac, "-d", str(libsrc / "out2"), str(libsrc / "com/example/lib/AarGreeter.java")], check=True)
        sp.run(["jar", "cf", str(libs / "greeter.jar"), "-C", str(libsrc / "out"), "."], check=True)
        aarwork = td / "aarwork"; (aarwork / "res/values").mkdir(parents=True)
        sp.run(["jar", "cf", str(aarwork / "classes.jar"), "-C", str(libsrc / "out2"), "."], check=True)
        (aarwork / "AndroidManifest.xml").write_text('<manifest package="com.example.aarlib" />')
        (aarwork / "res/values/strings.xml").write_text('<resources><string name="aar_string">from aar</string></resources>')
        with zf.ZipFile(libs / "aarlib.aar", "w") as z:
            for f in aarwork.rglob("*"):
                if f.is_file(): z.write(f, f.relative_to(aarwork))
        main_java = projd / "app/src/main/java/com/example/withdeps/MainActivity.java"
        main_java.write_text(main_java.read_text().replace(
            'tv.setText("Hello from Withdeps - forged with AndForge");',
            'tv.setText(com.example.lib.Greeter.hello() + com.example.aarlib.AarGreeter.yo());'))
        if "Greeter" not in main_java.read_text():
            # scaffold text differs by title-casing; fall back to a full rewrite
            main_java.write_text(
                "package com.example.withdeps;\nimport android.app.Activity;import android.os.Bundle;import android.widget.TextView;\n"
                "public class MainActivity extends Activity { @Override protected void onCreate(Bundle b){ super.onCreate(b); TextView tv=new TextView(this); tv.setText(com.example.lib.Greeter.hello()+com.example.aarlib.AarGreeter.yo()); setContentView(tv);} }")
        p, r = cli_json("build", str(projd))
        check("v11-deps-build", Path(r.get("apk", "")).is_file() and r.get("signed_and_verified") is True, str(r)[:200])
        check("v11-deps-jars", len(r.get("deps", {}).get("jars", [])) >= 2, str(r.get("deps")))
        check("v11-deps-aars", r.get("deps", {}).get("aars") == ["aarlib.aar"], str(r.get("deps")))

        # ================= v1.1: NDK / JNI =================
        if andforge.find_ndk(andforge.find_sdk()):
            projn = td / "withnative"
            cli("new", str(projn), "--name", "withnative", "--package", "com.example.withnative")
            jni = projn / "app/src/main/jni"; jni.mkdir(parents=True)
            (jni / "andforge-native.json").write_text('{"lib": "hello"}')
            (jni / "hello.c").write_text(
                "#include <jni.h>\nJNIEXPORT jint JNICALL Java_com_example_withnative_MainActivity_answer(JNIEnv* e, jobject t) { return 42; }\n")
            mn = projn / "app/src/main/java/com/example/withnative/MainActivity.java"
            mn.write_text(
                "package com.example.withnative;\nimport android.app.Activity;import android.os.Bundle;import android.widget.TextView;\n"
                "public class MainActivity extends Activity { static { System.loadLibrary(\"hello\"); } public native int answer(); "
                "@Override protected void onCreate(Bundle b){ super.onCreate(b); TextView tv=new TextView(this); tv.setText(\"answer=\"+answer()); setContentView(tv);} }")
            p, r = cli_json("build", str(projn))
            apkn = Path(r.get("apk", ""))
            check("v11-ndk-build", apkn.is_file() and r.get("signed_and_verified") is True, str(r)[:200])
            check("v11-ndk-abis", set(r.get("native", {}).get("abis", [])) == {"arm64-v8a", "armeabi-v7a", "x86_64"}, str(r.get("native")))
            if apkn.is_file():
                with zf.ZipFile(apkn) as z:
                    names = z.namelist()
                    so = z.read("lib/arm64-v8a/libhello.so") if "lib/arm64-v8a/libhello.so" in names else b""
                check("v11-ndk-so-in-apk", so[:4] == b"\x7fELF" and len(so) > 1000)
                import struct
                machine = struct.unpack("<H", so[18:20])[0] if len(so) > 20 else 0
                check("v11-ndk-so-is-aarch64", machine == 183, str(machine))
        else:
            check("v11-ndk-build", False, "NDK not found")

        # ================= v1.1: UI designer =================
        projg = td / "designgen"
        cli("new", str(projg), "--name", "designgen", "--package", "com.example.designgen")
        spec = td / "spec.json"
        spec.write_text(json.dumps({"orientation": "vertical", "padding": 16, "children": [
            {"type": "TextView", "text": "Forge Title", "textSize": 24},
            {"type": "EditText", "hint": "Your name"},
            {"type": "Button", "text": "Build it"}]}))
        p, r = cli_json("design", str(projg), "--spec", str(spec), "--out-name", "activity_main")
        layfile = projg / "app/src/main/res/layout/activity_main.xml"
        check("v11-design-generate", layfile.is_file() and "Forge Title" in layfile.read_text())
        try:
            ET.parse(layfile); okx = True
        except Exception:
            okx = False
        check("v11-design-xml-valid", okx)
        p, r = cli_json("design", str(projg), "--layout", "activity_main")
        svgfile = Path(r.get("svg_file", ""))
        check("v11-design-preview", svgfile.is_file() and "Forge Title" in svgfile.read_text() and "Build it" in svgfile.read_text(), str(r)[:200])
        check("v11-design-no-missing-refs", r.get("missing_refs") == [])
        (projg / "app/src/main/res/layout/broken.xml").write_text(
            '<TextView xmlns:android="http://schemas.android.com/apk/res/android" android:layout_width="wrap_content" '
            'android:layout_height="wrap_content" android:text="@string/does_not_exist" />')
        p, r = cli_json("design", str(projg), "--layout", "broken")
        check("v11-design-missing-ref-detected", "@string/does_not_exist" in r.get("missing_refs", []), str(r.get("missing_refs")))
        p, r = cli_json("check", str(projg))
        check("v11-lint-AF110", any(i["code"] == "AF110" for i in r["issues"]), str(r["issues"])[:200])

    print(f"\n{PASS} passed, {FAIL} failed")

    return 1 if FAIL else 0

if __name__ == "__main__":
    sys.exit(main())
