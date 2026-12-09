$ErrorActionPreference = "Stop"

# Builds "VVFP Big Window.dll" (native\vvfp_big_window): the game's window opens at New Believers' size, 1024x768,
# in A New Home, The Lost Children, The Secret City and The Tree of Life (the owner, 2026-12-05: "Always big").
# 32-bit, static CRT, like every other companion.  The rows pin the DLL by SHA-256: re-run
# scripts\build_big_window_feature.py after a rebuild.

$projectRoot = Split-Path -Parent $PSScriptRoot
$nativeRoot = Join-Path $projectRoot "native\vvfp_big_window"
$outputRoot = Join-Path $projectRoot "assets\big_window"
$sdkRoot = "C:\Program Files (x86)\Windows Kits\10"
$sdkVersion = "10.0.26100.0"
$vsTools = "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025"

New-Item -ItemType Directory -Path $outputRoot -Force | Out-Null
# The intermediate files go to a folder of this run's own, so two builds never share them.
$work = Join-Path ([System.IO.Path]::GetTempPath()) ("vvfp_big_window_" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $work -Force | Out-Null

function Invoke-Build([string[]]$extra, [string]$def, [string]$out) {
    & (Join-Path $vsTools "bin\Hostx64\x86\cl.exe") `
        /nologo `
        /LD `
        /O2 `
        /MT `
        /W4 `
        @extra `
        /I (Join-Path $vsTools "include") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\um") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\shared") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\ucrt") `
        (Join-Path $nativeRoot "vvfp_big_window.c") `
        ("/Fo" + (Join-Path $work "vvfp_big_window.obj")) `
        /link `
        /Brepro `
        ("/DEF:" + (Join-Path $nativeRoot $def)) `
        ("/LIBPATH:" + (Join-Path $vsTools "lib\x86")) `
        ("/LIBPATH:" + (Join-Path $sdkRoot "Lib\$sdkVersion\um\x86")) `
        ("/LIBPATH:" + (Join-Path $sdkRoot "Lib\$sdkVersion\ucrt\x86")) `
        ("/IMPLIB:" + (Join-Path $work "vvfp_big_window.lib")) `
        ("/OUT:" + $out) `
        /RELEASE `
        kernel32.lib user32.lib
    if ($LASTEXITCODE -ne 0) {
        throw "Native Big Window DLL compilation failed ($out)."
    }
}

try {
    Invoke-Build @() "vvfp_big_window.def" (Join-Path $outputRoot "VVFP Big Window.dll")

    # The TEST build: the same source compiled with VVFP_TEST, which adds the export the harness uses (the mapped
    # copy of the game).  It goes to tests\test_dlls\ and is never shipped.
    $testRoot = Join-Path $projectRoot "tests\test_dlls"
    New-Item -ItemType Directory -Path $testRoot -Force | Out-Null
    Invoke-Build @("/DVVFP_TEST") "vvfp_big_window_test.def" (Join-Path $testRoot "VVFP Big Window.test.dll")
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
}
