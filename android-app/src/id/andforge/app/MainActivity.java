package id.andforge.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.MediaStore;
import android.text.Editable;
import android.text.Spannable;
import android.text.TextWatcher;
import android.text.style.ForegroundColorSpan;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.HorizontalScrollView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.xmlpull.v1.XmlPullParser;
import org.xmlpull.v1.XmlPullParserFactory;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/**
 * AndForge - the Android IDE app. Project manager, code editor with syntax
 * highlighting, deterministic lint (AF101-AF110), project indexer, UI-designer
 * preview, and ZIP export. Pure framework, zero dependencies, fully offline.
 * Companion app to the AndForge engine (github.com/jawaadalah/andforge).
 */
public class MainActivity extends Activity {
    static final int NAVY = 0xFF0A1931, BG = 0xFF0D1B2E, CARD = 0xFF16283F,
            ORANGE = 0xFFFF7A00, TXT = 0xFFE8EEF5, MUTED = 0xFF9FB2C8,
            GREEN = 0xFF7BD88A, RED = 0xFFFF7A6B, YELLOW = 0xFFFFD479;
    static final String AGP = "9.5.0", GRADLE = "9.6.0";
    static final int COMPILE_SDK = 37, TARGET_SDK = 36, MIN_SDK = 26;

    File projectsRoot;
    File curProject;      // current project dir
    File curDir;          // current browsed dir inside project
    File curFile;         // file open in editor
    LinearLayout rootView;

    // ------------------------------------------------------------ lifecycle
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        projectsRoot = new File(getFilesDir(), "projects");
        projectsRoot.mkdirs();
        if (!new File(projectsRoot, "hello").exists()) {
            try { scaffold(new File(projectsRoot, "hello"), "hello", "com.andforge.hello", "java"); }
            catch (Exception e) { toast("Seed failed: " + e.getMessage()); }
        }
        showProjects();
    }

    // ------------------------------------------------------------ UI helpers
    LinearLayout screen(String title, boolean back) {
        rootView = new LinearLayout(this);
        rootView.setOrientation(LinearLayout.VERTICAL);
        rootView.setBackgroundColor(BG);
        LinearLayout bar = new LinearLayout(this);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setBackgroundColor(NAVY);
        bar.setPadding(dp(12), dp(10), dp(12), dp(10));
        bar.setGravity(Gravity.CENTER_VERTICAL);
        if (back) {
            TextView bk = tv("‹", 26, ORANGE);
            bk.setPadding(0, 0, dp(10), 0);
            bk.setOnClickListener(v -> showProjects());
            bar.addView(bk);
        }
        TextView t = tv(title, 19, TXT);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        bar.addView(t, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        TextView brand = tv("AndForge", 13, ORANGE);
        bar.addView(brand);
        rootView.addView(bar);
        setContentView(rootView);
        return rootView;
    }
    ScrollView scrollInto(LinearLayout parent) {
        ScrollView sv = new ScrollView(this);
        LinearLayout body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(14), dp(12), dp(14), dp(20));
        sv.addView(body);
        parent.addView(sv, new LinearLayout.LayoutParams(-1, 0, 1));
        return sv;
    }
    LinearLayout bodyOf(ScrollView sv) { return (LinearLayout) sv.getChildAt(0); }
    TextView tv(String s, float sp, int color) {
        TextView t = new TextView(this);
        t.setText(s); t.setTextSize(sp); t.setTextColor(color);
        return t;
    }
    Button btn(String label, View.OnClickListener cb) {
        Button b = new Button(this);
        b.setText(label); b.setTextColor(Color.WHITE); b.setTextSize(14);
        b.setBackgroundColor(ORANGE); b.setAllCaps(false);
        b.setOnClickListener(cb);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.setMargins(0, dp(6), 0, dp(6));
        b.setLayoutParams(lp);
        return b;
    }
    Button btnGhost(String label, View.OnClickListener cb) {
        Button b = btn(label, cb); b.setBackgroundColor(CARD); b.setTextColor(TXT);
        return b;
    }
    LinearLayout card() {
        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL);
        c.setBackgroundColor(CARD);
        c.setPadding(dp(12), dp(10), dp(12), dp(10));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.setMargins(0, dp(5), 0, dp(5));
        c.setLayoutParams(lp);
        return c;
    }
    int dp(int v) { return (int) (v * getResources().getDisplayMetrics().density + 0.5f); }
    void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_LONG).show(); }

    // ------------------------------------------------------------ projects screen
    void showProjects() {
        curProject = null;
        LinearLayout root = screen("Projects", false);
        ScrollView sv = scrollInto(root); LinearLayout body = bodyOf(sv);
        body.addView(tv("Build real Android apps on this phone.\nScaffold - edit - check - design - export.", 13, MUTED));
        File[] list = projectsRoot.listFiles();
        List<File> projs = new ArrayList<>();
        if (list != null) for (File f : list) if (f.isDirectory()) projs.add(f);
        Collections.sort(projs, Comparator.comparing(File::getName));
        for (File p : projs) {
            LinearLayout c = card();
            TextView name = tv(p.getName(), 17, TXT); name.setTypeface(Typeface.DEFAULT_BOLD);
            c.addView(name);
            String pkg = readPackageOf(p);
            c.addView(tv("package: " + (pkg == null ? "?" : pkg) + "   -   tap to open", 12, MUTED));
            c.setOnClickListener(v -> openProject(p));
            c.setOnLongClickListener(v -> { confirmDelete(p); return true; });
            body.addView(c);
        }
        if (projs.isEmpty()) body.addView(tv("No projects yet - create your first one below.", 13, MUTED));
        body.addView(btn("+  New project", v -> dialogNewProject()));
        body.addView(btnGhost("Toolchain & device info", v -> showInfo()));
        body.addView(tv("Long-press a project to delete it. Projects live in the app's private storage; export ZIPs land in Download/AndForge.", 11, MUTED));
    }
    String readPackageOf(File proj) {
        File g = findFile(proj, "build.gradle.kts");
        if (g == null) g = findFile(proj, "build.gradle");
        if (g != null) {
            Matcher m = Pattern.compile("namespace\\s*=\\s*\"([\\w.]+)\"").matcher(readText(g));
            if (m.find()) return m.group(1);
        }
        File man = findFile(proj, "AndroidManifest.xml");
        if (man != null) {
            Matcher m = Pattern.compile("package=\"([\\w.]+)\"").matcher(readText(man));
            if (m.find()) return m.group(1);
        }
        return null;
    }
    void dialogNewProject() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL); box.setPadding(dp(16), dp(8), dp(16), 0);
        EditText name = input("Project name (e.g. myapp)"); box.addView(name);
        EditText pkg = input("Package (e.g. com.example.myapp)"); box.addView(pkg);
        EditText lang = input("Language: java or kotlin"); lang.setText("java"); box.addView(lang);
        new AlertDialog.Builder(this).setTitle("New project").setView(box)
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Create", (d, w) -> {
                String n = name.getText().toString().trim();
                String p = pkg.getText().toString().trim();
                String l = lang.getText().toString().trim().toLowerCase();
                if (!n.matches("[a-z][a-z0-9-]*")) { toast("Invalid project name"); return; }
                if (!p.matches("[a-z][a-z0-9_]*(\\.[a-z][a-z0-9_]*)+")) { toast("Invalid package name"); return; }
                if (!l.equals("java") && !l.equals("kotlin")) { toast("Language must be java or kotlin"); return; }
                File dest = new File(projectsRoot, n);
                if (dest.exists()) { toast("Project already exists"); return; }
                try { scaffold(dest, n, p, l); toast("Created with AGP " + AGP + " / Gradle " + GRADLE); openProject(dest); }
                catch (Exception e) { toast("Failed: " + e.getMessage()); }
            }).show();
    }
    EditText input(String hint) {
        EditText e = new EditText(this);
        e.setHint(hint); e.setTextColor(TXT); e.setHintTextColor(MUTED);
        e.setSingleLine(true);
        return e;
    }
    void confirmDelete(File p) {
        new AlertDialog.Builder(this).setTitle("Delete project")
            .setMessage("Delete '" + p.getName() + "' and all its files?")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Delete", (d, w) -> { deleteRec(p); showProjects(); }).show();
    }

    // ------------------------------------------------------------ scaffold (mirrors the engine)
    void scaffold(File dest, String name, String pkg, String lang) throws Exception {
        String label = name.substring(0, 1).toUpperCase() + name.substring(1).replace("-", " ");
        String pkgPath = pkg.replace('.', '/');
        write(new File(dest, "settings.gradle.kts"),
            "pluginManagement {\n    repositories { google(); mavenCentral(); gradlePluginPortal() }\n}\n" +
            "dependencyResolutionManagement {\n    repositories { google(); mavenCentral() }\n}\n" +
            "rootProject.name = \"" + name + "\"\ninclude(\":app\")\n");
        write(new File(dest, "build.gradle.kts"),
            "plugins {\n    id(\"com.android.application\") version \"" + AGP + "\" apply false\n}\n");
        write(new File(dest, "gradle/libs.versions.toml"),
            "[versions]\nagp = \"" + AGP + "\"\n\n[plugins]\nandroid-application = { id = \"com.android.application\", version.ref = \"agp\" }\n");
        write(new File(dest, "gradle/wrapper/gradle-wrapper.properties"),
            "distributionBase=GRADLE_USER_HOME\ndistributionPath=wrapper/dists\n" +
            "distributionUrl=https\\://services.gradle.org/distributions/gradle-" + GRADLE + "-bin.zip\n" +
            "zipStoreBase=GRADLE_USER_HOME\nzipStorePath=wrapper/dists\n");
        write(new File(dest, "gradle.properties"), "org.gradle.jvmargs=-Xmx2048m\nandroid.useAndroidX=true\n");
        write(new File(dest, "app/build.gradle.kts"),
            "plugins {\n    id(\"com.android.application\")\n    // AGP 9 has Kotlin support built in.\n}\n\nandroid {\n" +
            "    namespace = \"" + pkg + "\"\n    compileSdk = " + COMPILE_SDK + "\n\n    defaultConfig {\n" +
            "        applicationId = \"" + pkg + "\"\n        minSdk = " + MIN_SDK + "\n        targetSdk = " + TARGET_SDK + "\n" +
            "        versionCode = 1\n        versionName = \"1.0\"\n    }\n    compileOptions {\n" +
            "        sourceCompatibility = JavaVersion.VERSION_17\n        targetCompatibility = JavaVersion.VERSION_17\n    }\n}\n");
        write(new File(dest, "app/src/main/AndroidManifest.xml"),
            "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<manifest xmlns:android=\"http://schemas.android.com/apk/res/android\">\n" +
            "    <application android:label=\"" + label + "\" android:theme=\"@style/Theme.App\">\n" +
            "        <activity android:name=\".MainActivity\" android:exported=\"true\">\n" +
            "            <intent-filter>\n                <action android:name=\"android.intent.action.MAIN\" />\n" +
            "                <category android:name=\"android.intent.category.LAUNCHER\" />\n            </intent-filter>\n" +
            "        </activity>\n    </application>\n</manifest>\n");
        String act;
        if (lang.equals("kotlin")) {
            act = "package " + pkg + "\n\nimport android.app.Activity\nimport android.os.Bundle\nimport android.widget.TextView\n\n" +
                  "class MainActivity : Activity() {\n    override fun onCreate(savedInstanceState: Bundle?) {\n" +
                  "        super.onCreate(savedInstanceState)\n        val tv = TextView(this)\n" +
                  "        tv.text = \"Hello from " + label + " - forged with AndForge\"\n        tv.textSize = 20f\n" +
                  "        tv.setPadding(48, 48, 48, 48)\n        setContentView(tv)\n    }\n}\n";
            write(new File(dest, "app/src/main/java/" + pkgPath + "/MainActivity.kt"), act);
        } else {
            act = "package " + pkg + ";\n\nimport android.app.Activity;\nimport android.os.Bundle;\nimport android.widget.TextView;\n\n" +
                  "public class MainActivity extends Activity {\n    @Override\n    protected void onCreate(Bundle savedInstanceState) {\n" +
                  "        super.onCreate(savedInstanceState);\n        TextView tv = new TextView(this);\n" +
                  "        tv.setText(\"Hello from " + label + " - forged with AndForge\");\n        tv.setTextSize(20);\n" +
                  "        tv.setPadding(48, 48, 48, 48);\n        setContentView(tv);\n    }\n}\n";
            write(new File(dest, "app/src/main/java/" + pkgPath + "/MainActivity.java"), act);
        }
        write(new File(dest, "app/src/main/res/values/themes.xml"),
            "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<resources>\n    <style name=\"Theme.App\" parent=\"android:Theme.Material.Light.NoActionBar\" />\n</resources>\n");
        write(new File(dest, "app/src/main/res/values/strings.xml"),
            "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<resources>\n    <string name=\"app_name\">" + label + "</string>\n</resources>\n");
        write(new File(dest, ".gitignore"), "*.iml\n.gradle/\nbuild/\nlocal.properties\n.idea/\n*.apk\n");
        write(new File(dest, "README.md"), "# " + label + "\n\nScaffolded by the AndForge app. AGP " + AGP +
              " - Gradle " + GRADLE + " - compileSdk " + COMPILE_SDK + " - targetSdk " + TARGET_SDK + ".\n");
    }

    // ------------------------------------------------------------ project hub + files
    void openProject(File p) {
        curProject = p; curDir = p;
        showFiles();
    }
    void showFiles() {
        LinearLayout root = screen(curProject.getName(), true);
        LinearLayout bar2 = new LinearLayout(this);
        bar2.setOrientation(LinearLayout.HORIZONTAL);
        bar2.setPadding(dp(10), dp(4), dp(10), dp(4));
        bar2.addView(smallBtn("Check", v -> showCheck()));
        bar2.addView(smallBtn("Index", v -> showIndex()));
        bar2.addView(smallBtn("Design", v -> showDesignMenu()));
        bar2.addView(smallBtn("Export ZIP", v -> exportZip()));
        root.addView(bar2);
        ScrollView sv = scrollInto(root); LinearLayout body = bodyOf(sv);
        String rel = curDir.equals(curProject) ? "/" : "/" + relPath(curProject, curDir) + "/";
        body.addView(tv(rel, 12, ORANGE));
        if (!curDir.equals(curProject)) {
            LinearLayout up = card(); up.addView(tv("..  (up)", 15, TXT));
            up.setOnClickListener(v -> { curDir = curDir.getParentFile(); showFiles(); });
            body.addView(up);
        }
        File[] entries = curDir.listFiles();
        List<File> dirs = new ArrayList<>(), files = new ArrayList<>();
        if (entries != null) for (File f : entries) (f.isDirectory() ? dirs : files).add(f);
        Comparator<File> byName = Comparator.comparing(File::getName);
        Collections.sort(dirs, byName); Collections.sort(files, byName);
        for (File d : dirs) {
            LinearLayout c = card();
            c.addView(tv("📁  " + d.getName(), 15, TXT));
            c.setOnClickListener(v -> { curDir = d; showFiles(); });
            c.setOnLongClickListener(v -> { confirmDeleteEntry(d); return true; });
            body.addView(c);
        }
        for (File f : files) {
            LinearLayout c = card();
            c.addView(tv("📄  " + f.getName() + "   (" + f.length() + " B)", 14, TXT));
            c.setOnClickListener(v -> openEditor(f));
            c.setOnLongClickListener(v -> { confirmDeleteEntry(f); return true; });
            body.addView(c);
        }
        body.addView(btnGhost("+ New file here", v -> dialogNewEntry(false)));
        body.addView(btnGhost("+ New folder here", v -> dialogNewEntry(true)));
    }
    Button smallBtn(String label, View.OnClickListener cb) {
        Button b = new Button(this);
        b.setText(label); b.setTextSize(12); b.setAllCaps(false);
        b.setTextColor(TXT); b.setBackgroundColor(CARD);
        b.setOnClickListener(cb);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -2, 1);
        lp.setMargins(dp(3), 0, dp(3), 0);
        b.setLayoutParams(lp);
        return b;
    }
    void dialogNewEntry(boolean folder) {
        EditText name = input(folder ? "Folder name" : "File name (e.g. notes.txt)");
        new AlertDialog.Builder(this).setTitle(folder ? "New folder" : "New file").setView(name)
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Create", (d, w) -> {
                String n = name.getText().toString().trim();
                if (n.isEmpty() || n.contains("/") || n.contains("..")) { toast("Invalid name"); return; }
                File f = new File(curDir, n);
                try {
                    if (folder) { f.mkdirs(); }
                    else { f.getParentFile().mkdirs(); write(f, ""); openEditor(f); return; }
                    curDir = f; showFiles();
                } catch (Exception e) { toast("Failed: " + e.getMessage()); }
            }).show();
    }
    void confirmDeleteEntry(File f) {
        new AlertDialog.Builder(this).setTitle("Delete")
            .setMessage("Delete '" + f.getName() + "'?")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Delete", (d, w) -> { deleteRec(f); showFiles(); }).show();
    }

    // ------------------------------------------------------------ editor
    EditText editorEt; TextView gutter; Handler hlHandler = new Handler(Looper.getMainLooper());
    boolean highlighting = false;
    void openEditor(File f) {
        curFile = f;
        LinearLayout root = screen(f.getName(), true);
        LinearLayout bar2 = new LinearLayout(this);
        bar2.setOrientation(LinearLayout.HORIZONTAL);
        bar2.setPadding(dp(10), dp(4), dp(10), dp(4));
        bar2.addView(smallBtn("Save", v -> { saveEditor(); }));
        bar2.addView(smallBtn("Share text", v -> shareText(editorEt.getText().toString())));
        bar2.addView(smallBtn("Files", v -> showFiles()));
        root.addView(bar2);
        ScrollView sv = new ScrollView(this);
        HorizontalScrollView hsv = new HorizontalScrollView(this);
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        gutter = tv("1", 12, MUTED);
        gutter.setTypeface(Typeface.MONOSPACE);
        gutter.setPadding(dp(8), dp(8), dp(8), dp(8));
        gutter.setGravity(Gravity.TOP | Gravity.END);
        row.addView(gutter);
        editorEt = new EditText(this);
        editorEt.setText(readText(f));
        editorEt.setTextColor(TXT);
        editorEt.setTextSize(12.5f);
        editorEt.setTypeface(Typeface.MONOSPACE);
        editorEt.setBackgroundColor(0xFF0A1420);
        editorEt.setPadding(dp(8), dp(8), dp(16), dp(8));
        editorEt.setHorizontallyScrolling(true);
        editorEt.setGravity(Gravity.TOP | Gravity.START);
        LinearLayout.LayoutParams elp = new LinearLayout.LayoutParams(dp(1400), -2);
        editorEt.setLayoutParams(elp);
        row.addView(editorEt);
        hsv.addView(row); sv.addView(hsv);
        root.addView(sv, new LinearLayout.LayoutParams(-1, 0, 1));
        editorEt.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s, int a, int b, int c) {}
            public void onTextChanged(CharSequence s, int a, int b, int c) { updateGutter(); }
            public void afterTextChanged(Editable e) {
                hlHandler.removeCallbacksAndMessages(null);
                hlHandler.postDelayed(() -> highlight(editorEt), 450);
            }
        });
        updateGutter(); highlight(editorEt);
    }
    void updateGutter() {
        if (editorEt == null || gutter == null) return;
        int lines = 1;
        String s = editorEt.getText().toString();
        for (int i = 0; i < s.length(); i++) if (s.charAt(i) == '\n') lines++;
        StringBuilder g = new StringBuilder();
        for (int i = 1; i <= lines; i++) g.append(i).append('\n');
        gutter.setText(g.toString());
    }
    void saveEditor() {
        try { write(curFile, editorEt.getText().toString()); toast("Saved " + curFile.getName()); }
        catch (Exception e) { toast("Save failed: " + e.getMessage()); }
    }
    void shareText(String text) {
        Intent i = new Intent(Intent.ACTION_SEND);
        i.setType("text/plain"); i.putExtra(Intent.EXTRA_TEXT, text);
        startActivity(Intent.createChooser(i, "Share file content"));
    }
    static final Pattern P_COMMENT = Pattern.compile("//.*|/\\*[\\s\\S]*?\\*/|<!--[\\s\\S]*?-->", Pattern.MULTILINE);
    static final Pattern P_STRING = Pattern.compile("\"([^\"\\\\]|\\\\.)*\"|'[^']*'");
    static final Pattern P_KEYWORD = Pattern.compile("\\b(package|import|class|interface|enum|object|fun|val|var|public|private|protected|internal|static|final|abstract|override|void|int|long|boolean|double|float|char|byte|short|new|return|if|else|for|while|do|switch|case|break|continue|try|catch|finally|throw|throws|extends|implements|this|super|null|true|false|in|is|as|when|data|sealed|companion|lateinit|by|lazy|xmlns|android)\\b");
    static final Pattern P_ANNOT = Pattern.compile("@\\w+");
    static final Pattern P_NUMBER = Pattern.compile("\\b\\d+(\\.\\d+)?[fLl]?\\b");
    void highlight(EditText et) {
        if (highlighting || et == null) return;
        Editable e = et.getEditableText();
        String s = e.toString();
        if (s.length() > 80000) return;
        highlighting = true;
        int sel = et.getSelectionStart();
        ForegroundColorSpan[] old = e.getSpans(0, s.length(), ForegroundColorSpan.class);
        for (ForegroundColorSpan sp : old) e.removeSpan(sp);
        apply(e, P_COMMENT, 0xFF6A9955);
        apply(e, P_STRING, 0xFFCE9178);
        apply(e, P_KEYWORD, 0xFF569CD6);
        apply(e, P_ANNOT, 0xFFFFD479);
        apply(e, P_NUMBER, 0xFFB5CEA8);
        if (sel >= 0 && sel <= s.length()) et.setSelection(sel);
        highlighting = false;
    }
    void apply(Editable e, Pattern p, int color) {
        Matcher m = p.matcher(e.toString());
        while (m.find()) e.setSpan(new ForegroundColorSpan(color), m.start(), m.end(), Spannable.SPAN_EXCLUSIVE_EXCLUSIVE);
    }

    // ------------------------------------------------------------ lint (AF101-AF110)
    void showCheck() {
        LinearLayout root = screen("Check - " + curProject.getName(), true);
        ScrollView sv = scrollInto(root); LinearLayout body = bodyOf(sv);
        List<String[]> issues = lint(curProject);
        int errors = 0;
        for (String[] i : issues) if (i[1].equals("error")) errors++;
        TextView head = tv(issues.isEmpty() ? "✔ No issues found" : "⚠ " + issues.size() + " issue(s), " + errors + " error(s)", 16,
                issues.isEmpty() ? GREEN : YELLOW);
        head.setTypeface(Typeface.DEFAULT_BOLD);
        body.addView(head);
        for (String[] i : issues) {
            LinearLayout c = card();
            TextView t = tv(i[0] + "  " + i[1].toUpperCase(), 13, i[1].equals("error") ? RED : YELLOW);
            t.setTypeface(Typeface.DEFAULT_BOLD);
            c.addView(t);
            c.addView(tv(i[2], 13, TXT));
            if (i.length > 3 && !i[3].isEmpty()) c.addView(tv("Fix: " + i[3], 12, MUTED));
            body.addView(c);
        }
        body.addView(btnGhost("Back to files", v -> showFiles()));
    }
    List<String[]> lint(File proj) {
        List<String[]> out = new ArrayList<>();
        File man = findFile(proj, "AndroidManifest.xml");
        if (man == null) { out.add(new String[]{"AF101", "error", "AndroidManifest.xml missing", "Every project needs one"}); return out; }
        String mtext = readText(man);
        boolean launcher = mtext.contains("android.intent.action.MAIN") && mtext.contains("android.intent.category.LAUNCHER");
        if (!launcher) out.add(new String[]{"AF102", "error", "No launcher activity (MAIN + LAUNCHER)", "Add the intent-filter to your main activity"});
        String gradle = allGradleText(proj);
        Matcher m = Pattern.compile("targetSdk\\s*=?\\s*(\\d+)").matcher(gradle);
        if (m.find() && Integer.parseInt(m.group(1)) < TARGET_SDK)
            out.add(new String[]{"AF103", "warning", "targetSdk " + m.group(1) + " below modern " + TARGET_SDK, "Raise targetSdk to " + TARGET_SDK});
        m = Pattern.compile("compileSdk\\s*=?\\s*(\\d+)").matcher(gradle);
        if (m.find() && Integer.parseInt(m.group(1)) < COMPILE_SDK)
            out.add(new String[]{"AF104", "warning", "compileSdk " + m.group(1) + " below modern " + COMPILE_SDK, "Raise compileSdk to " + COMPILE_SDK});
        String pkgAttr = null;
        Matcher pm = Pattern.compile("package=\"([\\w.]+)\"").matcher(mtext);
        if (pm.find()) pkgAttr = pm.group(1);
        if (!gradle.contains("namespace") && pkgAttr == null)
            out.add(new String[]{"AF105", "error", "No namespace in Gradle config and no manifest package", "Set namespace in build.gradle.kts"});
        File toml = findFile(proj, "libs.versions.toml");
        if (toml != null) {
            Matcher am = Pattern.compile("agp\\s*=\\s*\"(\\d+)\\.(\\d+)\\.(\\d+)\"").matcher(readText(toml));
            if (am.find()) {
                int[] v = {Integer.parseInt(am.group(1)), Integer.parseInt(am.group(2)), Integer.parseInt(am.group(3))};
                if (v[0] < 9 || (v[0] == 9 && v[1] < 5))
                    out.add(new String[]{"AF106", "warning", "AGP " + v[0] + "." + v[1] + "." + v[2] + " older than " + AGP, "Upgrade AGP to " + AGP + " with Gradle " + GRADLE});
            }
        }
        File wrap = findFile(proj, "gradle-wrapper.properties");
        if (wrap != null) {
            Matcher wm = Pattern.compile("gradle-(\\d+)\\.(\\d+)").matcher(readText(wrap));
            if (wm.find() && (Integer.parseInt(wm.group(1)) < 9 || (Integer.parseInt(wm.group(1)) == 9 && Integer.parseInt(wm.group(2)) < 6)))
                out.add(new String[]{"AF107", "warning", "Gradle wrapper " + wm.group(1) + "." + wm.group(2) + " older than " + GRADLE, "Point the wrapper at gradle-" + GRADLE});
        }
        if (gradle.contains("org.jetbrains.kotlin.android"))
            out.add(new String[]{"AF108", "warning", "Legacy kotlin-android plugin; AGP 9 has Kotlin built in", "Remove the kotlin-android plugin"});
        List<File> srcs = new ArrayList<>(); collectByExt(proj, srcs, ".java", ".kt");
        if (srcs.isEmpty()) out.add(new String[]{"AF109", "error", "No Java/Kotlin sources found", "Add sources under app/src/main/java"});
        // AF110 broken resource refs in layouts
        Set<String> strings = resNames(proj, "string"), colors = resNames(proj, "color"), drawables = drawableNames(proj);
        List<File> layouts = new ArrayList<>(); collectLayouts(proj, layouts);
        for (File lay : layouts) {
            Matcher rm = Pattern.compile("@(string|color|drawable|mipmap)/([\\w.]+)").matcher(readText(lay));
            Set<String> seen = new HashSet<>();
            while (rm.find()) {
                String kind = rm.group(1), nm = rm.group(2), key = kind + "/" + nm;
                if (!seen.add(key)) continue;
                Set<String> pool = kind.equals("string") ? strings : kind.equals("color") ? colors : drawables;
                if (!pool.contains(nm))
                    out.add(new String[]{"AF110", "error", lay.getName() + " references missing @" + key, "Define the resource or fix the reference"});
            }
        }
        return out;
    }
    String allGradleText(File proj) {
        StringBuilder sb = new StringBuilder();
        List<File> gs = new ArrayList<>(); collectGradle(proj, gs);
        for (File g : gs) sb.append(readText(g)).append('\n');
        return sb.toString();
    }
    void collectGradle(File d, List<File> out) {
        File[] fs = d.listFiles(); if (fs == null) return;
        for (File f : fs) {
            if (f.isDirectory()) { if (!f.getName().equals("build")) collectGradle(f, out); }
            else if (f.getName().startsWith("build.gradle")) out.add(f);
        }
    }
    Set<String> resNames(File proj, String tag) {
        Set<String> names = new HashSet<>();
        List<File> vals = new ArrayList<>(); collectValues(proj, vals);
        for (File vf : vals) {
            Matcher m = Pattern.compile("<" + tag + " name=\"([\\w.]+)\"").matcher(readText(vf));
            while (m.find()) names.add(m.group(1));
        }
        return names;
    }
    void collectValues(File d, List<File> out) {
        File[] fs = d.listFiles(); if (fs == null) return;
        for (File f : fs) {
            if (f.isDirectory()) { if (!f.getName().equals("build")) collectValues(f, out); }
            else if (f.getParentFile() != null && f.getParentFile().getName().startsWith("values") && f.getName().endsWith(".xml")) out.add(f);
        }
    }
    Set<String> drawableNames(File proj) {
        Set<String> names = new HashSet<>();
        List<File> all = new ArrayList<>(); collectAll(proj, all);
        for (File f : all) {
            File parent = f.getParentFile();
            if (parent != null && (parent.getName().startsWith("drawable") || parent.getName().startsWith("mipmap"))) {
                String n = f.getName(); int dot = n.lastIndexOf('.');
                names.add(dot > 0 ? n.substring(0, dot) : n);
            }
        }
        return names;
    }
    void collectLayouts(File d, List<File> out) {
        File[] fs = d.listFiles(); if (fs == null) return;
        for (File f : fs) {
            if (f.isDirectory()) { if (!f.getName().equals("build")) collectLayouts(f, out); }
            else if (f.getParentFile() != null && f.getParentFile().getName().startsWith("layout") && f.getName().endsWith(".xml")) out.add(f);
        }
    }
    void collectByExt(File d, List<File> out, String... exts) {
        File[] fs = d.listFiles(); if (fs == null) return;
        for (File f : fs) {
            if (f.isDirectory()) { if (!f.getName().equals("build") && !f.getName().equals(".git")) collectByExt(f, out, exts); }
            else for (String e : exts) if (f.getName().endsWith(e)) { out.add(f); break; }
        }
    }
    void collectAll(File d, List<File> out) {
        File[] fs = d.listFiles(); if (fs == null) return;
        for (File f : fs) {
            if (f.isDirectory()) { if (!f.getName().equals("build")) collectAll(f, out); }
            else out.add(f);
        }
    }

    // ------------------------------------------------------------ index
    void showIndex() {
        LinearLayout root = screen("Index - " + curProject.getName(), true);
        ScrollView sv = scrollInto(root); LinearLayout body = bodyOf(sv);
        List<File> srcs = new ArrayList<>(); collectByExt(curProject, srcs, ".java", ".kt");
        int loc = 0; Map<String, String> classes = new HashMap<>(); int methods = 0;
        Pattern classRe = Pattern.compile("\\b(?:class|object|interface)\\s+([A-Za-z_]\\w*)");
        Pattern methRe = Pattern.compile("\\b(?:public|private|protected|fun|override)\\s+[\\w<>\\[\\], ?]*\\s(\\w+)\\s*\\(");
        for (File f : srcs) {
            String t = readText(f);
            loc += t.split("\n").length;
            Matcher cm = classRe.matcher(t);
            while (cm.find()) classes.put(cm.group(1), relPath(curProject, f));
            Matcher mm = methRe.matcher(t);
            while (mm.find()) methods++;
        }
        body.addView(tv("Files: " + srcs.size() + "   Classes: " + classes.size() + "   Methods: " + methods + "   LOC: " + loc, 14, TXT));
        File man = findFile(curProject, "AndroidManifest.xml");
        if (man != null) {
            Matcher am = Pattern.compile("android:name=\"([^\"]+)\"").matcher(readText(man));
            List<String> acts = new ArrayList<>();
            String mt = readText(man);
            Matcher act = Pattern.compile("<activity[^>]*android:name=\"([^\"]+)\"").matcher(mt);
            while (act.find()) acts.add(act.group(1));
            if (!acts.isEmpty()) body.addView(tv("Activities: " + acts, 13, MUTED));
        }
        for (Map.Entry<String, String> e : classes.entrySet()) {
            LinearLayout c = card();
            c.addView(tv(e.getKey(), 15, TXT));
            c.addView(tv(e.getValue(), 11, MUTED));
            final File target = new File(curProject, e.getValue());
            c.setOnClickListener(v -> openEditor(target));
            body.addView(c);
        }
        body.addView(btnGhost("Back to files", v -> showFiles()));
    }

    // ------------------------------------------------------------ designer
    void showDesignMenu() {
        LinearLayout root = screen("Designer - " + curProject.getName(), true);
        ScrollView sv = scrollInto(root); LinearLayout body = bodyOf(sv);
        body.addView(tv("Generate a layout, then preview it rendered natively.", 13, MUTED));
        EditText title = input("Title text"); title.setText("Hello from AndForge"); body.addView(title);
        EditText hint = input("Input hint"); hint.setText("Your name"); body.addView(hint);
        EditText button = input("Button text"); button.setText("Forge it"); body.addView(button);
        body.addView(btn("Generate activity_main.xml", v -> {
            String xml = "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n" +
                "<LinearLayout xmlns:android=\"http://schemas.android.com/apk/res/android\"\n" +
                "    android:orientation=\"vertical\"\n    android:layout_width=\"match_parent\"\n" +
                "    android:layout_height=\"match_parent\"\n    android:padding=\"16dp\">\n" +
                "    <TextView\n        android:layout_width=\"wrap_content\"\n        android:layout_height=\"wrap_content\"\n" +
                "        android:text=\"" + escXml(title.getText().toString()) + "\"\n        android:textSize=\"22sp\" />\n" +
                "    <EditText\n        android:layout_width=\"match_parent\"\n        android:layout_height=\"wrap_content\"\n" +
                "        android:hint=\"" + escXml(hint.getText().toString()) + "\" />\n" +
                "    <Button\n        android:layout_width=\"match_parent\"\n        android:layout_height=\"wrap_content\"\n" +
                "        android:text=\"" + escXml(button.getText().toString()) + "\" />\n</LinearLayout>\n";
            File lay = new File(curProject, "app/src/main/res/layout/activity_main.xml");
            try { write(lay, xml); toast("Layout generated"); previewLayout(lay); }
            catch (Exception e) { toast("Failed: " + e.getMessage()); }
        }));
        List<File> layouts = new ArrayList<>(); collectLayouts(curProject, layouts);
        if (!layouts.isEmpty()) body.addView(tv("Preview an existing layout:", 14, TXT));
        for (File lay : layouts) {
            LinearLayout c = card(); c.addView(tv("🎨  " + lay.getName(), 15, TXT));
            c.setOnClickListener(v -> previewLayout(lay));
            body.addView(c);
        }
        body.addView(btnGhost("Back to files", v -> showFiles()));
    }
    String escXml(String s) { return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;"); }
    void previewLayout(File lay) {
        LinearLayout root = screen("Preview - " + lay.getName(), true);
        ScrollView sv = scrollInto(root); LinearLayout body = bodyOf(sv);
        try {
            Map<String, String> strings = new HashMap<>();
            List<File> vals = new ArrayList<>(); collectValues(curProject, vals);
            for (File vf : vals) {
                Matcher m = Pattern.compile("<string name=\"([\\w.]+)\">([^<]*)</string>").matcher(readText(vf));
                while (m.find()) strings.put(m.group(1), m.group(2));
            }
            XmlPullParser p = XmlPullParserFactory.newInstance().newPullParser();
            p.setInput(new ByteArrayInputStream(readText(lay).getBytes(StandardCharsets.UTF_8)), "utf-8");
            View v = buildView(p, strings);
            if (v != null) body.addView(v);
            else body.addView(tv("Could not render this layout.", 14, RED));
        } catch (Exception e) {
            body.addView(tv("Preview error: " + e.getMessage(), 14, RED));
        }
        body.addView(btnGhost("Edit XML", v -> openEditor(lay)));
        body.addView(btnGhost("Back to files", v -> showFiles()));
    }
    View buildView(XmlPullParser p, Map<String, String> strings) throws Exception {
        int ev = p.getEventType();
        while (ev != XmlPullParser.START_TAG && ev != XmlPullParser.END_DOCUMENT) ev = p.next();
        if (ev != XmlPullParser.START_TAG) return null;
        return buildNode(p, strings);
    }
    View buildNode(XmlPullParser p, Map<String, String> strings) throws Exception {
        String ns = "http://schemas.android.com/apk/res/android";
        String tag = p.getName();
        if (tag.equals("LinearLayout")) {
            LinearLayout ll = new LinearLayout(this);
            ll.setOrientation("horizontal".equals(p.getAttributeValue(ns, "orientation")) ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
            String pad = p.getAttributeValue(ns, "padding");
            if (pad != null) { int d = dpVal(pad); ll.setPadding(d, d, d, d); }
            String bgv = p.getAttributeValue(ns, "background");
            if (bgv != null && bgv.startsWith("#")) try { ll.setBackgroundColor(Color.parseColor(bgv)); } catch (Exception ignored) {}
            int ev = p.next();
            while (!(ev == XmlPullParser.END_TAG && tag.equals(p.getName()))) {
                if (ev == XmlPullParser.START_TAG) {
                    View child = buildNode(p, strings);
                    if (child != null) ll.addView(child);
                }
                ev = p.next();
                if (ev == XmlPullParser.END_DOCUMENT) break;
            }
            return ll;
        }
        String text = resolveRef(p.getAttributeValue(ns, "text"), strings);
        String hint = resolveRef(p.getAttributeValue(ns, "hint"), strings);
        String size = p.getAttributeValue(ns, "textSize");
        TextView t;
        if (tag.equals("Button")) { t = new Button(this); }
        else if (tag.equals("EditText")) { EditText et = new EditText(this); et.setHint(hint); et.setEnabled(false); t = et; }
        else t = new TextView(this);
        if (text != null) t.setText(text);
        t.setTextColor(0xFF212121);
        if (size != null) { Matcher m = Pattern.compile("([\\d.]+)sp").matcher(size); if (m.find()) t.setTextSize(Float.parseFloat(m.group(1))); }
        String bg = p.getAttributeValue(ns, "background");
        if (bg != null && bg.startsWith("#")) try { t.setBackgroundColor(Color.parseColor(bg)); } catch (Exception ignored) {}
        else if (t instanceof Button || t instanceof EditText) t.setBackgroundColor(0xFFE8EAF6);
        int depth = 1; int ev = p.next();
        while (ev != XmlPullParser.END_DOCUMENT && depth > 0) {
            if (ev == XmlPullParser.START_TAG) depth++;
            else if (ev == XmlPullParser.END_TAG) depth--;
            if (depth > 0) ev = p.next();
        }
        return t;
    }
    String resolveRef(String v, Map<String, String> strings) {
        if (v == null) return null;
        if (v.startsWith("@string/")) { String s = strings.get(v.substring(8)); return s != null ? s : v; }
        return v;
    }
    int dpVal(String v) { Matcher m = Pattern.compile("([\\d.]+)dp").matcher(v); return m.find() ? dp((int) Float.parseFloat(m.group(1))) : 0; }

    // ------------------------------------------------------------ info + export
    void showInfo() {
        LinearLayout root = screen("Toolchain & device", true);
        ScrollView sv = scrollInto(root); LinearLayout body = bodyOf(sv);
        LinearLayout c = card();
        c.addView(tv("Modern matrix (AndForge 1.1)", 15, ORANGE));
        c.addView(tv("AGP " + AGP + "  -  Gradle " + GRADLE + "  -  JDK 17\ncompileSdk " + COMPILE_SDK +
                     "  -  targetSdk " + TARGET_SDK + "  -  minSdk " + MIN_SDK + "\nKotlin 2.4.21 (fast path, via kotlinc)  -  NDK r27c", 13, TXT));
        body.addView(c);
        LinearLayout c2 = card();
        c2.addView(tv("This device", 15, ORANGE));
        c2.addView(tv("Android " + Build.VERSION.RELEASE + " (API " + Build.VERSION.SDK_INT + ")\n" +
                      "Model: " + Build.MANUFACTURER + " " + Build.MODEL + "\nABI: " + Build.SUPPORTED_ABIS[0], 13, TXT));
        body.addView(c2);
        LinearLayout c3 = card();
        c3.addView(tv("Building the APK", 15, ORANGE));
        String cmds = "In Termux (or any terminal with the AndForge engine):\n\n" +
                      "python3 andforge.py doctor\npython3 andforge.py check myapp\npython3 andforge.py build myapp\n\n" +
                      "Fast path: aapt2 - javac/kotlinc - d8 - zipalign - apksigner.\nFull projects: andforge build myapp --gradle";
        c3.addView(tv(cmds, 12.5f, TXT));
        body.addView(c3);
        body.addView(btn("Copy build commands", v -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            cm.setPrimaryClip(ClipData.newPlainText("andforge", "python3 andforge.py doctor\npython3 andforge.py check myapp\npython3 andforge.py build myapp"));
            toast("Copied");
        }));
        body.addView(btnGhost("Back", v -> showProjects()));
    }
    void exportZip() {
        try {
            File tmp = new File(getCacheDir(), curProject.getName() + ".zip");
            try (ZipOutputStream z = new ZipOutputStream(new FileOutputStream(tmp))) {
                zipDir(curProject, curProject, z);
            }
            String name = curProject.getName() + ".zip";
            if (Build.VERSION.SDK_INT >= 29) {
                ContentValues cv = new ContentValues();
                cv.put(MediaStore.Downloads.DISPLAY_NAME, name);
                cv.put(MediaStore.Downloads.MIME_TYPE, "application/zip");
                cv.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/AndForge");
                Uri uri = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv);
                if (uri == null) throw new Exception("MediaStore insert failed");
                try (OutputStream os = getContentResolver().openOutputStream(uri);
                     InputStream is = new FileInputStream(tmp)) {
                    byte[] buf = new byte[8192]; int n;
                    while ((n = is.read(buf)) > 0) os.write(buf, 0, n);
                }
                toast("Exported to Download/AndForge/" + name);
            } else {
                File out = new File(getExternalFilesDir(null), name);
                copyFile(tmp, out);
                toast("Exported to " + out.getAbsolutePath());
            }
        } catch (Exception e) { toast("Export failed: " + e.getMessage()); }
    }
    void zipDir(File base, File dir, ZipOutputStream z) throws Exception {
        File[] fs = dir.listFiles(); if (fs == null) return;
        for (File f : fs) {
            if (f.isDirectory()) { if (!f.getName().equals("build")) zipDir(base, f, z); }
            else {
                z.putNextEntry(new ZipEntry(relPath(base, f)));
                try (InputStream is = new FileInputStream(f)) {
                    byte[] buf = new byte[8192]; int n;
                    while ((n = is.read(buf)) > 0) z.write(buf, 0, n);
                }
                z.closeEntry();
            }
        }
    }

    // ------------------------------------------------------------ IO helpers
    static String readText(File f) {
        try {
            StringBuilder sb = new StringBuilder();
            try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(f), StandardCharsets.UTF_8))) {
                char[] buf = new char[4096]; int n;
                while ((n = r.read(buf)) > 0) sb.append(buf, 0, n);
            }
            return sb.toString();
        } catch (Exception e) { return ""; }
    }
    static void write(File f, String content) throws Exception {
        f.getParentFile().mkdirs();
        try (FileOutputStream os = new FileOutputStream(f)) {
            os.write(content.getBytes(StandardCharsets.UTF_8));
        }
    }
    static File findFile(File d, String name) {
        File[] fs = d.listFiles(); if (fs == null) return null;
        for (File f : fs) if (f.isFile() && f.getName().equals(name)) return f;
        for (File f : fs) if (f.isDirectory() && !f.getName().equals("build")) {
            File r = findFile(f, name); if (r != null) return r;
        }
        return null;
    }
    static String relPath(File base, File f) {
        return base.toPath().relativize(f.toPath()).toString();
    }
    static void deleteRec(File f) {
        if (f.isDirectory()) { File[] fs = f.listFiles(); if (fs != null) for (File c : fs) deleteRec(c); }
        f.delete();
    }
    static void copyFile(File a, File b) throws Exception {
        try (InputStream is = new FileInputStream(a); OutputStream os = new FileOutputStream(b)) {
            byte[] buf = new byte[8192]; int n;
            while ((n = is.read(buf)) > 0) os.write(buf, 0, n);
        }
    }
}
