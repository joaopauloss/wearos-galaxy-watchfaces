pluginManagement {
    repositories { google(); mavenCentral(); gradlePluginPortal() }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories { google(); mavenCentral() }
}

rootProject.name = "wearos-galaxy-watchfaces"

// Cada pasta com um watchface.xml e uma watchface; pasta nova entra sozinha.
rootDir.listFiles()!!.sorted()
    .filter { File(it, "build.gradle.kts").isFile && File(it, "src/main/res/raw/watchface.xml").isFile }
    .forEach { include(":${it.name}") }
