plugins {
    id("com.android.application")
    // AGP 9 has Kotlin support built in - no separate Kotlin plugin needed.
}

android {
    namespace = "com.andforge.hello"
    compileSdk = 37

    defaultConfig {
        applicationId = "com.andforge.hello"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
