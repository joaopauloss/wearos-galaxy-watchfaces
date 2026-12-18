# Valida, compila e mede a memoria de uma watchface para um modelo de relogio.
# Uso: powershell -ExecutionPolicy Bypass -File .\build.ps1 [-Face brasa] [-Model ultra] [-Install]
# Modelos: tools\devices.json. Ferramentas: pasta .toolchain ou, sem ela, JAVA_HOME e ANDROID_HOME.
param(
    [string]$Face = 'brasa',
    [string]$Model = 'ultra',
    [switch]$Install
)
$ErrorActionPreference = 'Stop'
$tools = Join-Path $PSScriptRoot '.toolchain'

$devices = Get-Content (Join-Path $PSScriptRoot 'tools\devices.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$device = $devices.$Model
if (-not $device) { throw "Modelo '$Model' nao existe. Use um destes: $($devices.PSObject.Properties.Name -join ', ')" }
if (-not (Test-Path (Join-Path $PSScriptRoot "$Face\src\main\res\raw\watchface.xml"))) { throw "Watchface '$Face' nao existe" }
$wff = $device.wff

$jdk = Get-ChildItem "$tools\jdk" -Directory -Filter 'jdk-17*' -ErrorAction SilentlyContinue | Select-Object -First 1
if ($jdk) { $env:JAVA_HOME = $jdk.FullName }
if (Test-Path "$tools\android-sdk") { $env:ANDROID_HOME = "$tools\android-sdk" }
if (Test-Path "$tools\gradle") { $env:GRADLE_USER_HOME = "$tools\gradle" }
foreach ($name in 'JAVA_HOME', 'ANDROID_HOME') {
    $value = [Environment]::GetEnvironmentVariable($name)
    if (-not $value -or -not (Test-Path $value)) { throw "$name nao aponta para uma pasta. Veja 'Preparar o computador' no README.md" }
}
foreach ($jar in 'wff-validator.jar', 'memory-footprint.jar') {
    if (-not (Test-Path "$tools\wff\$jar")) { throw "Falta .toolchain\wff\$jar. Veja 'Preparar o computador' no README.md" }
}
$java = "$env:JAVA_HOME\bin\java.exe"

function Test-Exit([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step falhou (codigo $LASTEXITCODE)" }
}

Push-Location $PSScriptRoot
try {
    Write-Host "== 1/3 Validando o XML ($($device.name), WFF $wff)"
    & $java -jar "$tools\wff\wff-validator.jar" $wff "$Face\src\main\res\raw\watchface.xml"
    Test-Exit 'Validacao'

    Write-Host '== 2/3 Compilando'
    $variant = $Model.Substring(0, 1).ToUpper() + $Model.Substring(1)
    & .\gradlew.bat ":${Face}:assemble${variant}Release" --console=plain --no-daemon
    Test-Exit 'Compilacao'
    $apk = Resolve-Path "$Face\build\outputs\apk\$Model\release\$Face-$Model-release.apk"

    Write-Host '== 3/3 Medindo a memoria'
    & $java -jar "$tools\wff\memory-footprint.jar" --watch-face $apk --schema-version $wff --ambient-limit-mb 10 --active-limit-mb 100 --apply-v1-offload-limitations --estimate-optimization
    Test-Exit 'Memoria'
    Write-Host "APK: $apk"

    if ($Install) {
        Write-Host '== Instalando no relogio'
        $adb = "$env:ANDROID_HOME\platform-tools\adb.exe"
        # O mesmo relogio pode aparecer duas vezes (IP e mDNS): agrupa pelo numero de serie.
        $found = @(& $adb devices | Select-String '^(\S+)\s+device$' | ForEach-Object {
            $id = $_.Matches[0].Groups[1].Value
            [pscustomobject]@{ Id = $id; Serial = "$(& $adb -s $id shell getprop ro.serialno)".Trim() }
        } | Sort-Object Serial -Unique)
        if ($found.Count -ne 1) { throw "Esperava 1 relogio conectado por adb, achei $($found.Count)" }
        & $adb -s $found[0].Id install -r $apk
        Test-Exit 'Instalacao'
    }
}
finally { Pop-Location }
