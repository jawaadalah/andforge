#!/usr/bin/env python3
"""
AndForge - the lean, modern Android IDE engine.

Scaffold, check, analyze and build real Android apps from a phone (Termux),
a terminal, CI, or anywhere Python 3 runs. Zero dependencies (stdlib only).

Two honest build paths:
  * gradle - full modern projects through the project's own Gradle wrapper
             (AGP 9.5 / Gradle 9.6 / JDK 17 era).
  * fast   - dependency-free Java projects through the direct pipeline
             aapt2 -> javac -> d8 -> zipalign -> apksigner. Seconds, offline.

AndForge is original code. It is inspired by the idea behind AndroidIDE
(archived Oct 2024) and deliberately avoids its failure mode: no vendored
compilers, no 59 modules, no hand-rolled language servers.
"""
import argparse, json, os, re, shutil, subprocess, sys, time, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

VERSION = "1.0.0"

# Modern toolchain matrix, researched 2026-11-28 from the official
# AGP 9.5.0 release notes (developer.android.com).
MATRIX = {
    "agp": "9.5.0",
    "gradle": "9.6.0",
    "jdk": 17,
    "build_tools": "36.0.0",
    "compile_sdk": 37,
    "target_sdk": 36,
    "min_sdk": 26,
    "ndk_default": "28.2.13676358",
    "kotlin": "built-in (AGP 9)",
}
ANDROIDIDE_FROZEN = {"agp": "8.5.0", "gradle_tooling": "8.6", "kotlin": "1.9.24"}

PKG_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")

def out(obj, as_json, human=None):
    if as_json:
        print(json.dumps(obj, indent=2, ensure_ascii=False))
    else:
        print(human if human is not None else json.dumps(obj, indent=2, ensure_ascii=False))

def run(cmd, cwd=None, timeout=600):
    t0 = time.time()
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return {"cmd": [str(c) for c in cmd], "code": p.returncode,
            "stdout": p.stdout[-4000:], "stderr": p.stderr[-4000:],
            "seconds": round(time.time() - t0, 2)}

# ---------------------------------------------------------------- scaffold
def _manifest(package, label):
    return f'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:label="{label}"
        android:theme="@style/Theme.App">
        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
'''

def _main_activity_java(package, label):
    return f'''package {package};

import android.app.Activity;
import android.os.Bundle;
import android.widget.TextView;

public class MainActivity extends Activity {{
    @Override
    protected void onCreate(Bundle savedInstanceState) {{
        super.onCreate(savedInstanceState);
        TextView tv = new TextView(this);
        tv.setText("Hello from {label} - forged with AndForge");
        tv.setTextSize(20);
        tv.setPadding(48, 48, 48, 48);
        setContentView(tv);
    }}
}}
'''

def _main_activity_kotlin(package, label):
    return f'''package {package}

import android.app.Activity
import android.os.Bundle
import android.widget.TextView

class MainActivity : Activity() {{
    override fun onCreate(savedInstanceState: Bundle?) {{
        super.onCreate(savedInstanceState)
        val tv = TextView(this)
        tv.text = "Hello from {label} - forged with AndForge"
        tv.textSize = 20f
        tv.setPadding(48, 48, 48, 48)
        setContentView(tv)
    }}
}}
'''

def scaffold(dest, name, package, lang="java"):
    dest = Path(dest)
    if dest.exists() and any(dest.iterdir()):
        raise SystemExit(f"error: {dest} exists and is not empty")
    if not PKG_RE.match(package):
        raise SystemExit(f"error: invalid package name '{package}'")
    app = dest / "app"
    src_pkg = app / "src/main/java" / Path(*package.split("."))
    res = app / "src/main/res"
    for d in (src_pkg, res / "values", dest / "gradle/wrapper"):
        d.mkdir(parents=True, exist_ok=True)
    label = name.replace("-", " ").title()
    files = {}
    files["settings.gradle.kts"] = f'''pluginManagement {{
    repositories {{ google(); mavenCentral(); gradlePluginPortal() }}
}}
dependencyResolutionManagement {{
    repositories {{ google(); mavenCentral() }}
}}
rootProject.name = "{name}"
include(":app")
'''
    files["build.gradle.kts"] = f'''plugins {{
    id("com.android.application") version "{MATRIX['agp']}" apply false
}}
'''
    files["gradle/libs.versions.toml"] = f'''[versions]
agp = "{MATRIX['agp']}"

[plugins]
android-application = {{ id = "com.android.application", version.ref = "agp" }}
'''
    files["gradle/wrapper/gradle-wrapper.properties"] = (
        "distributionBase=GRADLE_USER_HOME\ndistributionPath=wrapper/dists\n"
        f"distributionUrl=https\\://services.gradle.org/distributions/gradle-{MATRIX['gradle']}-bin.zip\n"
        "zipStoreBase=GRADLE_USER_HOME\nzipStorePath=wrapper/dists\n")
    files["gradle.properties"] = "org.gradle.jvmargs=-Xmx2048m\nandroid.useAndroidX=true\n"
    files["app/build.gradle.kts"] = f'''plugins {{
    id("com.android.application")
    // AGP 9 has Kotlin support built in - no separate Kotlin plugin needed.
}}

android {{
    namespace = "{package}"
    compileSdk = {MATRIX['compile_sdk']}

    defaultConfig {{
        applicationId = "{package}"
        minSdk = {MATRIX['min_sdk']}
        targetSdk = {MATRIX['target_sdk']}
        versionCode = 1
        versionName = "1.0"
    }}
    compileOptions {{
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }}
}}
'''
    files["app/src/main/AndroidManifest.xml"] = _manifest(package, label)
    act = _main_activity_kotlin(package, label) if lang == "kotlin" else _main_activity_java(package, label)
    ext = "kt" if lang == "kotlin" else "java"
    files[f"app/src/main/java/{'/'.join(package.split('.'))}/MainActivity.{ext}"] = act
    files["app/src/main/res/values/themes.xml"] = '''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="Theme.App" parent="android:Theme.Material.Light.NoActionBar" />
</resources>
'''
    files["app/src/main/res/values/strings.xml"] = f'''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">{label}</string>
</resources>
'''
    files[".gitignore"] = "*.iml\n.gradle/\nbuild/\nlocal.properties\n.idea/\n*.apk\n"
    files["README.md"] = (f"# {label}\n\nAndroid app scaffolded by AndForge {VERSION}.\n"
                          f"AGP {MATRIX['agp']} - Gradle {MATRIX['gradle']} - JDK {MATRIX['jdk']} - "
                          f"compileSdk {MATRIX['compile_sdk']} - targetSdk {MATRIX['target_sdk']}.\n\n"
                          "Open in Android Studio, build with `./gradlew assembleDebug`, "
                          "or use AndForge itself: `andforge check .` and `andforge build .`.\n")
    written = []
    for rel, content in files.items():
        p = dest / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        written.append(rel)
    return {"project": str(dest), "name": name, "package": package, "lang": lang,
            "matrix": MATRIX, "files": sorted(written)}

# ---------------------------------------------------------------- doctor
def _java_major():
    exe = shutil.which("java")
    if not exe:
        return None, None
    p = subprocess.run([exe, "-version"], capture_output=True, text=True)
    text = p.stderr + p.stdout
    m = re.search(r'version "(\d+)', text)
    return exe, (int(m.group(1)) if m else None)

def find_sdk():
    for env in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if os.environ.get(env) and Path(os.environ[env]).is_dir():
            return Path(os.environ[env])
    for cand in (Path.home() / "Android/Sdk", Path.home() / "android-sdk",
                 Path("/opt/android-sdk"), Path(os.environ.get("ANDFORGE_SDK", "/nonexistent"))):
        if cand.is_dir():
            return cand
    return None

def _versions_in(folder):
    if not folder or not Path(folder).is_dir():
        return []
    return sorted((p.name for p in Path(folder).iterdir() if p.is_dir()), reverse=True)

def doctor():
    java_exe, java_major = _java_major()
    sdk = find_sdk()
    platforms = _versions_in(sdk / "platforms") if sdk else []
    btools = _versions_in(sdk / "build-tools") if sdk else []
    checks = []
    def add(cid, ok, detail, fix):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail, "fix": fix})
    add("python", sys.version_info >= (3, 9), f"Python {sys.version.split()[0]}", "Install Python 3.9+")
    add("jdk", java_major is not None and java_major >= MATRIX["jdk"],
        f"java={java_exe} major={java_major}", f"Install JDK {MATRIX['jdk']}+ (Temurin recommended)")
    add("sdk", sdk is not None, f"ANDROID_HOME={sdk}", "Set ANDROID_HOME to your Android SDK")
    add("platform", any(p == f"android-{MATRIX['compile_sdk']}" for p in platforms) or bool(platforms),
        f"platforms={platforms}", f"Install platform android-{MATRIX['compile_sdk']} for Gradle builds; fast path uses the newest installed")
    add("build_tools", bool(btools), f"build-tools={btools}", f"Install SDK Build Tools {MATRIX['build_tools']}")
    add("gradle", shutil.which("gradle") is not None, f"gradle={shutil.which('gradle')}",
        "Optional: projects carry their own wrapper (gradlew)")
    ready_fast = all(c["ok"] for c in checks if c["id"] in ("jdk", "sdk", "build_tools"))
    return {"matrix": MATRIX, "checks": checks, "fast_build_ready": ready_fast,
            "gradle_build_ready": ready_fast and java_major is not None}

# ---------------------------------------------------------------- lint
NS = "{http://schemas.android.com/apk/res/android}"
def _parse_manifest(root):
    mpath = None
    for cand in (root / "app/src/main/AndroidManifest.xml", root / "AndroidManifest.xml",
                 root / "src/main/AndroidManifest.xml"):
        if cand.is_file():
            mpath = cand; break
    if mpath is None:
        hits = list(root.rglob("AndroidManifest.xml"))
        mpath = hits[0] if hits else None
    if mpath is None:
        return None, None
    try:
        return mpath, ET.parse(mpath).getroot()
    except ET.ParseError:
        return mpath, None

def lint(root):
    root = Path(root)
    issues = []
    def add(code, level, msg, fix=""):
        issues.append({"code": code, "level": level, "message": msg, "fix": fix})
    mpath, manifest = _parse_manifest(root)
    if manifest is None:
        add("AF101", "error", "AndroidManifest.xml missing or unparsable",
            "Every Android project needs a valid AndroidManifest.xml")
        return {"project": str(root), "issues": issues, "errors": 1, "warnings": 0}
    package = manifest.get("package")
    launcher = False
    perms = []
    for el in manifest.iter():
        if el.tag == "uses-permission":
            perms.append(el.get(NS + "name"))
        if el.tag == "activity" or el.tag == "activity-alias":
            for f in el.iter("intent-filter"):
                acts = {a.get(NS + "name") for a in f.iter("action")}
                cats = {c.get(NS + "name") for c in f.iter("category")}
                if "android.intent.action.MAIN" in acts and "android.intent.category.LAUNCHER" in cats:
                    launcher = True
    if not launcher:
        add("AF102", "error", "No launcher activity (MAIN + LAUNCHER intent-filter)",
            "Add the intent-filter to your main activity")
    gradle_files = list(root.rglob("build.gradle*"))
    text_all = ""
    for g in gradle_files:
        text_all += g.read_text(encoding="utf-8", errors="ignore") + "\n"
    m = re.search(r"targetSdk\s*=?\s*(\d+)", text_all)
    if m and int(m.group(1)) < MATRIX["target_sdk"]:
        add("AF103", "warning", f"targetSdk {m.group(1)} is below the modern {MATRIX['target_sdk']}",
            f"Raise targetSdk to {MATRIX['target_sdk']}")
    m = re.search(r"compileSdk\s*=?\s*(\d+)", text_all)
    if m and int(m.group(1)) < MATRIX["compile_sdk"]:
        add("AF104", "warning", f"compileSdk {m.group(1)} is below the modern {MATRIX['compile_sdk']}",
            f"Raise compileSdk to {MATRIX['compile_sdk']}")
    if gradle_files and "namespace" not in text_all and not package:
        add("AF105", "error", "No namespace in Gradle config and no manifest package",
            "Set namespace in build.gradle.kts (AGP 9 requires it)")
    m = re.search(r'com\.android\.application.*?(?:version\s+|:)["\']?(\d+)\.(\d+)', text_all)
    toml = root / "gradle/libs.versions.toml"
    agp_ver = None
    if toml.is_file():
        mm = re.search(r'agp\s*=\s*"(\d+)\.(\d+)\.(\d+)"', toml.read_text(encoding="utf-8", errors="ignore"))
        if mm: agp_ver = tuple(int(x) for x in mm.groups())
    if agp_ver and agp_ver < tuple(int(x) for x in MATRIX["agp"].split(".")):
        add("AF106", "warning", f"AGP {'.'.join(map(str, agp_ver))} is older than {MATRIX['agp']}",
            f"Upgrade AGP to {MATRIX['agp']} with Gradle {MATRIX['gradle']}")
    wrap = root / "gradle/wrapper/gradle-wrapper.properties"
    if wrap.is_file():
        mm = re.search(r"gradle-(\d+)\.(\d+)", wrap.read_text(encoding="utf-8", errors="ignore"))
        if mm and (int(mm.group(1)), int(mm.group(2))) < (9, 6):
            add("AF107", "warning", f"Gradle wrapper {mm.group(1)}.{mm.group(2)} is older than {MATRIX['gradle']}",
                f"Point the wrapper at gradle-{MATRIX['gradle']}-bin.zip")
    if re.search(r"org\.jetbrains\.kotlin\.android|id\(\s*[\"']kotlin-android[\"']|kotlin\(\s*[\"']android[\"']", text_all):
        add("AF108", "warning", "Legacy kotlin-android plugin found; AGP 9 has Kotlin built in",
            "Remove the kotlin-android plugin (keep kapt/KSP handling if you use them)")
    srcs = [p for p in root.rglob("*") if p.suffix in (".java", ".kt") and "build" not in p.parts]
    if not srcs:
        add("AF109", "error", "No Java/Kotlin sources found", "Add sources under app/src/main/java")
    errors = sum(1 for i in issues if i["level"] == "error")
    return {"project": str(root), "package": package, "permissions": perms,
            "launcher_activity": launcher, "issues": issues,
            "errors": errors, "warnings": len(issues) - errors}

# ---------------------------------------------------------------- index
CLASS_RE = re.compile(r"\b(?:class|object|interface|enum class)\s+([A-Za-z_][A-Za-z0-9_]*)")
METHOD_RE = re.compile(r"\b(?:public|private|protected|fun|static|final|override|\s)+\s*(?:[\w<>\[\], ?]+\s+)?([a-z][A-Za-z0-9_]*)\s*\(")
def index_project(root):
    root = Path(root)
    classes, methods, files = [], [], []
    loc = 0
    for p in sorted(root.rglob("*")):
        if p.suffix not in (".java", ".kt") or "build" in p.parts or ".git" in p.parts:
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        loc += text.count("\n") + 1
        rel = str(p.relative_to(root))
        files.append(rel)
        for cm in CLASS_RE.finditer(text):
            classes.append({"name": cm.group(1), "file": rel})
        for mm in METHOD_RE.finditer(text):
            if mm.group(1) not in ("if", "for", "while", "switch", "catch", "return"):
                methods.append({"name": mm.group(1), "file": rel})
    _, manifest = _parse_manifest(root)
    activities = []
    if manifest is not None:
        for el in manifest.iter():
            if el.tag in ("activity", "activity-alias"):
                activities.append(el.get(NS + "name"))
    return {"project": str(root), "files": files, "loc": loc,
            "classes": classes, "methods": methods, "activities": activities,
            "counts": {"files": len(files), "classes": len(classes), "methods": len(methods)}}

# ---------------------------------------------------------------- logcat
LOG_RE = re.compile(r"^(\d\d-\d\d \d\d:\d\d:\d\d\.\d+)\s+\d+\s+\d+\s+([VDIWEFA])\s+([^:]+):\s?(.*)$")
FRAME_RE = re.compile(r"at ([\w.$]+)\.([\w$<>]+)\((\w+\.(?:java|kt)):(\d+)\)")
def parse_logcat(path, project=None):
    lines = Path(path).read_text(encoding="utf-8", errors="ignore").splitlines()
    levels, tags, errors = {}, {}, []
    frames = []
    for ln in lines:
        m = LOG_RE.match(ln)
        if m:
            levels[m.group(2)] = levels.get(m.group(2), 0) + 1
            tag = m.group(3).strip()
            tags[tag] = tags.get(tag, 0) + 1
            if m.group(2) in ("E", "F", "A"):
                errors.append(ln.strip())
        fm = FRAME_RE.search(ln)
        if fm:
            frames.append({"class": fm.group(1), "method": fm.group(2),
                           "file": fm.group(3), "line": int(fm.group(4))})
    top_tags = sorted(tags.items(), key=lambda kv: -kv[1])[:10]
    hints = []
    if project:
        idx = index_project(project)
        known = {c["name"]: c["file"] for c in idx["classes"]}
        for fr in frames:
            simple = fr["class"].split(".")[-1].split("$")[0]
            if simple in known:
                hints.append({**fr, "project_file": known[simple]})
    return {"lines": len(lines), "levels": levels,
            "top_tags": [{"tag": t, "count": c} for t, c in top_tags],
            "errors": errors[:50], "error_count": len(errors),
            "crash_frames": frames[:50], "source_hints": hints[:20]}

# ---------------------------------------------------------------- build
def _newest(folder):
    vs = _versions_in(folder)
    return vs[0] if vs else None

def _find_keystore(work):
    ks = work / "andforge-debug.keystore"
    if ks.is_file():
        return ks
    javac = shutil.which("javac")
    keytool = str(Path(javac).parent / "keytool") if javac else shutil.which("keytool")
    if not keytool:
        return None
    p = subprocess.run([keytool, "-genkeypair", "-keystore", str(ks), "-alias", "andforge",
                        "-keyalg", "RSA", "-keysize", "2048", "-validity", "10950",
                        "-storepass", "andforge", "-keypass", "andforge",
                        "-dname", "CN=AndForge Debug,O=AndForge,C=ID"],
                       capture_output=True, text=True)
    return ks if p.returncode == 0 and ks.is_file() else None

def build_fast(root, out_apk=None):
    root = Path(root).resolve()
    sdk = find_sdk()
    if not sdk:
        raise SystemExit("error: Android SDK not found (set ANDROID_HOME)")
    bt_ver = _newest(sdk / "build-tools")
    plat = _newest(sdk / "platforms")
    if not bt_ver or not plat:
        raise SystemExit("error: SDK build-tools/platforms missing")
    bt = sdk / "build-tools" / bt_ver
    android_jar = sdk / "platforms" / plat / "android.jar"
    javac = shutil.which("javac")
    if not javac:
        raise SystemExit("error: javac not found (install JDK 17+)")
    mpath, manifest = _parse_manifest(root)
    if manifest is None:
        raise SystemExit("error: no valid AndroidManifest.xml")
    app_dir = mpath.parent
    while app_dir.name != "main" and app_dir.parent != app_dir:
        app_dir = app_dir.parent
    src_root = app_dir  # .../src/main
    java_dirs = [p for p in src_root.rglob("*.java")]
    if not java_dirs:
        raise SystemExit("error: fast path needs Java sources (use --gradle for Kotlin projects)")
    res_dir = src_root / "res"
    work = root / "build/andforge"
    if work.exists():
        shutil.rmtree(work)
    (work / "classes").mkdir(parents=True)
    (work / "dex").mkdir(parents=True)
    steps = []
    def step(name, cmd, cwd=None):
        r = run([str(c) for c in cmd], cwd=cwd)
        steps.append({"step": name, "code": r["code"], "seconds": r["seconds"]})
        if r["code"] != 0:
            raise SystemExit(f"error: step {name} failed\n{r['stderr'] or r['stdout']}")
        return r
    # Modern manifests carry no package attribute (the Gradle namespace does).
    # aapt2 still needs one, so link against a temporary copy with the
    # namespace injected; the project's own manifest is never touched.
    link_manifest = mpath
    if not manifest.get("package"):
        ns = None
        for g in root.rglob("build.gradle*"):
            mm = re.search(r'namespace\s*=\s*"([\w.]+)"', g.read_text(encoding="utf-8", errors="ignore"))
            if mm:
                ns = mm.group(1); break
        if not ns:
            raise SystemExit("error: manifest has no package and no Gradle namespace found")
        raw = mpath.read_text(encoding="utf-8")
        inject = f' package="{ns}"'
        if "versionCode" not in raw:
            inject += ' android:versionCode="1" android:versionName="1.0"'
        raw = re.sub(r"<manifest\b", f"<manifest{inject}", raw, count=1)
        link_manifest = work / "AndroidManifest.xml"
        link_manifest.write_text(raw, encoding="utf-8")
    compiled_res = None
    if res_dir.is_dir():
        compiled_res = work / "res.zip"
        step("aapt2-compile", [bt / "aapt2", "compile", "--dir", res_dir, "-o", compiled_res])
    link_cmd = [bt / "aapt2", "link", "-I", android_jar, "--manifest", link_manifest,
                "--java", work / "gen", "-o", work / "unsigned.apk"]
    if compiled_res:
        link_cmd.append(compiled_res)
    step("aapt2-link", link_cmd)
    sources = [str(p) for p in java_dirs] + [str(p) for p in (work / "gen").rglob("*.java")]
    step("javac", [javac, "-encoding", "UTF-8", "--release", "11",
                   "-classpath", android_jar, "-d", work / "classes"] + sources)
    class_files = [str(p) for p in (work / "classes").rglob("*.class")]
    step("d8", [bt / "d8", "--min-api", str(MATRIX["min_sdk"]), "--lib", android_jar,
                "--output", work / "dex"] + class_files)
    with zipfile.ZipFile(work / "unsigned.apk", "a") as z:
        z.write(work / "dex/classes.dex", "classes.dex")
    step("zipalign", [bt / "zipalign", "-f", "4", work / "unsigned.apk", work / "aligned.apk"])
    ks = _find_keystore(work)
    if not ks:
        raise SystemExit("error: could not create debug keystore")
    final = Path(out_apk) if out_apk else root / "build/andforge/app-debug.apk"
    final.parent.mkdir(parents=True, exist_ok=True)
    step("apksigner-sign", [bt / "apksigner", "sign", "--ks", ks, "--ks-pass", "pass:andforge",
                            "--key-pass", "pass:andforge", "--out", final, work / "aligned.apk"])
    v = run([str(bt / "apksigner"), "verify", "--print-certs", str(final)])
    with zipfile.ZipFile(final) as z:
        names = z.namelist()
    return {"apk": str(final), "size_bytes": final.stat().st_size,
            "build_tools": bt_ver, "platform": plat, "steps": steps,
            "signed_and_verified": v["code"] == 0,
            "zip_entries": names}

def build_gradle(root):
    root = Path(root)
    wrapper = root / ("gradlew.bat" if os.name == "nt" else "gradlew")
    if not wrapper.is_file():
        raise SystemExit("error: no gradlew in project (scaffold with `andforge new` first)")
    r = run([str(wrapper), "assembleDebug", "--console=plain"], cwd=root, timeout=1800)
    apk = list(root.rglob("app/build/outputs/apk/debug/*.apk"))
    return {"code": r["code"], "tail": (r["stdout"] + r["stderr"])[-2000:],
            "apk": str(apk[0]) if apk else None}

def clean(root):
    root = Path(root).resolve()
    target = root / "build"
    removed = target.is_dir()
    if removed:
        if root not in target.parents:
            raise SystemExit("error: refusing to clean outside the project")
        shutil.rmtree(target)
    return {"project": str(root), "removed_build_dir": removed}

# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="andforge", description="AndForge - lean modern Android IDE engine")
    ap.add_argument("--version", action="version", version=f"AndForge {VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new"); p.add_argument("dest"); p.add_argument("--name", required=True)
    p.add_argument("--package", required=True); p.add_argument("--lang", choices=["java", "kotlin"], default="java")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("doctor"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("check"); p.add_argument("project"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("index"); p.add_argument("project"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("logcat"); p.add_argument("file"); p.add_argument("--project")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("build"); p.add_argument("project")
    p.add_argument("--gradle", action="store_true"); p.add_argument("--out")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("versions"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("clean"); p.add_argument("project"); p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    as_json = getattr(a, "json", False)
    if a.cmd == "new":
        r = scaffold(a.dest, a.name, a.package, a.lang)
        out(r, as_json, f"Created {r['name']} ({r['package']}, {a.lang}) at {r['project']} - {len(r['files'])} files, AGP {MATRIX['agp']} / Gradle {MATRIX['gradle']}")
    elif a.cmd == "doctor":
        r = doctor()
        human = "\n".join(f"[{'OK' if c['ok'] else 'XX'}] {c['id']}: {c['detail']}" + ("" if c["ok"] else f" -> fix: {c['fix']}") for c in r["checks"])
        out(r, as_json, human + f"\nfast_build_ready={r['fast_build_ready']}")
    elif a.cmd == "check":
        r = lint(a.project)
        human = "\n".join(f"{i['code']} {i['level']}: {i['message']}" for i in r["issues"]) or "No issues found."
        out(r, as_json, human)
        return 1 if r["errors"] else 0
    elif a.cmd == "index":
        r = index_project(a.project)
        out(r, as_json, f"{r['counts']} loc={r['loc']} activities={r['activities']}")
    elif a.cmd == "logcat":
        r = parse_logcat(a.file, a.project)
        out(r, as_json, f"{r['lines']} lines, levels={r['levels']}, errors={r['error_count']}, top_tags={r['top_tags'][:3]}")
    elif a.cmd == "build":
        r = build_gradle(a.project) if a.gradle else build_fast(a.project, a.out)
        out(r, as_json, f"APK: {r.get('apk')} ({r.get('size_bytes', '?')} bytes) verified={r.get('signed_and_verified')}")
    elif a.cmd == "versions":
        out({"andforge": VERSION, "modern_matrix": MATRIX, "androidide_frozen": ANDROIDIDE_FROZEN}, as_json)
    elif a.cmd == "clean":
        out(clean(a.project), as_json)
    return 0

if __name__ == "__main__":
    sys.exit(main())
