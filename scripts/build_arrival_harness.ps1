param(
    [string]$OutDir = ""
)

$ErrorActionPreference = "Stop"

# Builds and runs the 32-bit runtime harness for the "Arrived" records and
# their one-time backfill (native/vvfp_cause_of_death/arrival_harness.c)
# against the shipped "VVFP Parentage Export.dll" and "VVFP Save Reset.dll"
# and the TEST build of "VVFP Cause of Death.dll", which the harness copies
# into "Virtual Villagers Fun Patcher Files" beside itself (as in a patched
# game) under their shipped names, in all five games' geometry, on
# real files under a throwaway save folder named after the harness
# (harness_ldw_tree.h leaves Documents\LDW as it found it). Linked at a fixed
# base with free memory above it (0x30000000) so it can place each game's
# villager table where the DLLs read it. Exit code 0 means every check passed.
#
# Without -OutDir each run builds into its own folder under %TEMP% and removes
# it afterwards. One shared %TEMP% folder made concurrent runs (two worktrees,
# two suites) fail with C1083/LNK1104 or run each other's executable. The
# executable keeps its basename, which names its LDW save folder and the
# harness_ldw_tree.h mutex that serialises the runs themselves. With -OutDir
# the caller owns that folder and the executable is left in it.

$projectRoot = Split-Path -Parent $PSScriptRoot
$nativeRoot = Join-Path $projectRoot "native\vvfp_cause_of_death"
$sharedRoot = Join-Path $projectRoot "native\shared"
$dll = Join-Path $projectRoot "assets\parentage\VVFP Parentage Export.dll"
$causeTest = Join-Path $projectRoot "tests\test_dlls\VVFP Cause of Death.test.dll"
$saveReset = Join-Path $projectRoot "assets\save_reset\VVFP Save Reset.dll"
$sdkRoot = "C:\Program Files (x86)\Windows Kits\10"
$sdkVersion = "10.0.26100.0"
$vsTools = "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.51.36231"

$ownsOutDir = -not $OutDir
if ($ownsOutDir) {
    $OutDir = Join-Path $env:TEMP ("vvfp_arrival_harness_" + [guid]::NewGuid().ToString("N"))
}
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
Push-Location $OutDir
try {
    & (Join-Path $vsTools "bin\Hostx64\x86\cl.exe") `
        /nologo `
        ("/Fo" + $OutDir + "\") `
        /O2 `
        /MT `
        /I (Join-Path $vsTools "include") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\um") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\shared") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\ucrt") `
        /I $sharedRoot `
        (Join-Path $nativeRoot "arrival_harness.c") `
        (Join-Path $sharedRoot "village_identity.c") `
        (Join-Path $sharedRoot "save_reset.c") `
        (Join-Path $sharedRoot "save_folder.c") `
        /link `
        /BASE:0x30000000 `
        /FIXED `
        /DYNAMICBASE:NO `
        ("/LIBPATH:" + (Join-Path $vsTools "lib\x86")) `
        ("/LIBPATH:" + (Join-Path $sdkRoot "Lib\$sdkVersion\um\x86")) `
        ("/LIBPATH:" + (Join-Path $sdkRoot "Lib\$sdkVersion\ucrt\x86")) `
        ("/OUT:" + (Join-Path $OutDir "arrival_harness.exe")) `
        kernel32.lib `
        user32.lib `
        shell32.lib
    if ($LASTEXITCODE -ne 0) {
        throw "Arrival harness compilation failed."
    }
    # A stand-in "VVFP VV1 Parentage.dll" (native/population_export/vv1_parentage_stub.c) for the
    # Unaccounted records' parents in A New Home; the harness puts it in its patcher folder for
    # that case only.
    $stubOut = Join-Path $OutDir "vv1_parentage_stub"
    New-Item -ItemType Directory -Path $stubOut -Force | Out-Null
    $popRoot = Join-Path $projectRoot "native\population_export"
    & (Join-Path $vsTools "bin\Hostx64\x86\cl.exe") `
        /nologo `
        ("/Fo" + $stubOut + "\") `
        /LD `
        /O2 `
        /MT `
        /I (Join-Path $vsTools "include") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\um") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\shared") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\ucrt") `
        (Join-Path $popRoot "vv1_parentage_stub.c") `
        /link `
        ("/DEF:" + (Join-Path $popRoot "vv1_parentage_stub.def")) `
        ("/LIBPATH:" + (Join-Path $vsTools "lib\x86")) `
        ("/LIBPATH:" + (Join-Path $sdkRoot "Lib\$sdkVersion\um\x86")) `
        ("/LIBPATH:" + (Join-Path $sdkRoot "Lib\$sdkVersion\ucrt\x86")) `
        ("/IMPLIB:" + (Join-Path $stubOut "vv1_parentage_stub.lib")) `
        ("/OUT:" + (Join-Path $stubOut "vv1_parentage_stub.dll")) `
        kernel32.lib
    if ($LASTEXITCODE -ne 0) {
        throw "Stand-in VV1 Parentage compilation failed."
    }
    # A stand-in "VVFP Devotion Faith.dll" (native/vvfp_cause_of_death/devotion_faith_stub.c) for New Believers'
    # "Faith changed" records at the save (cod_faith.inc); named as the real one, which the DLL finds loaded.
    $devotionOut = Join-Path $OutDir "devotion_faith_stub"
    New-Item -ItemType Directory -Path $devotionOut -Force | Out-Null
    & (Join-Path $vsTools "bin\Hostx64\x86\cl.exe") `
        /nologo `
        ("/Fo" + $devotionOut + "\") `
        /LD `
        /O2 `
        /MT `
        /I (Join-Path $vsTools "include") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\um") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\shared") `
        /I (Join-Path $sdkRoot "Include\$sdkVersion\ucrt") `
        (Join-Path $nativeRoot "devotion_faith_stub.c") `
        /link `
        ("/DEF:" + (Join-Path $nativeRoot "devotion_faith_stub.def")) `
        ("/LIBPATH:" + (Join-Path $vsTools "lib\x86")) `
        ("/LIBPATH:" + (Join-Path $sdkRoot "Lib\$sdkVersion\um\x86")) `
        ("/LIBPATH:" + (Join-Path $sdkRoot "Lib\$sdkVersion\ucrt\x86")) `
        ("/IMPLIB:" + (Join-Path $devotionOut "devotion_faith_stub.lib")) `
        ("/OUT:" + (Join-Path $devotionOut "VVFP Devotion Faith.dll")) `
        kernel32.lib
    if ($LASTEXITCODE -ne 0) {
        throw "Stand-in Devotion Faith compilation failed."
    }
    & (Join-Path $OutDir "arrival_harness.exe") $dll $causeTest $saveReset (Join-Path $stubOut "vv1_parentage_stub.dll") `
        (Join-Path $devotionOut "VVFP Devotion Faith.dll")
    if ($LASTEXITCODE -ne 0) {
        throw "Arrival harness reported failures."
    }
} finally {
    Pop-Location
    if ($ownsOutDir) {
        Remove-Item -LiteralPath $OutDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
