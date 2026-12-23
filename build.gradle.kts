plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
android {
    namespace = "com.example.doudizhucounter"
    compileSdk = 35
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildTypes {
        getByName("debug") {
            // Explicitly sign every debug APK with the Android Gradle debug keystore.
            signingConfig = signingConfigs.getByName("debug")
        }
    }
    defaultConfig {
        applicationId = "com.example.doudizhucounter"
        minSdk = 26
        targetSdk = 35
        versionCode = 31
        versionName = "0.11.18"
    }
}
dependencies {
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("com.google.android.material:material:1.12.0")
}
