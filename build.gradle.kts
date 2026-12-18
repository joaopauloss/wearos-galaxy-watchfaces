import com.android.build.api.dsl.ApplicationExtension
import groovy.json.JsonSlurper

plugins {
    id("com.android.application") version "9.0.0" apply false
}

// Configuracao comum a todas as watchfaces. Cada modelo de relogio de tools/devices.json vira um
// "flavor": usa src/main e, por cima, a arte propria em src/<modelo>/res.
@Suppress("UNCHECKED_CAST")
val devices = JsonSlurper().parse(file("tools/devices.json")) as Map<String, Map<String, Any>>

subprojects {
    plugins.withId("com.android.application") {
        configure<ApplicationExtension> {
            enableKotlin = false
            namespace = "watchfaces.${project.name}"
            compileSdk = 36
            buildToolsVersion = "36.0.0"

            defaultConfig {
                applicationId = "watchfaces.${project.name}"
                targetSdk = 36
                versionCode = 1
                versionName = "0.1.0"
            }

            flavorDimensions += "device"
            productFlavors {
                devices.forEach { (id, device) ->
                    create(id) {
                        dimension = "device"
                        val wff = (device["wff"] as Number).toInt()
                        minSdk = 32 + wff // WFF 3 = API 35 (Wear OS 5.1), WFF 4 = API 36 (Wear OS 6)
                        manifestPlaceholders["wffVersion"] = wff
                    }
                }
            }

            buildTypes {
                // minify remove o classes.dex: um pacote WFF nao pode conter codigo.
                debug { isMinifyEnabled = true }
                release {
                    isMinifyEnabled = true
                    isShrinkResources = false
                    // Uso pessoal. Para a Play Store, troque por uma chave propria.
                    signingConfig = signingConfigs.getByName("debug")
                }
            }
        }
    }
}
