param(
    # Where perfprobe.dll and inject.exe go: a folder OUTSIDE the repository (they are never committed or shipped).
    [Parameter(Mandatory = $true)][string]$OutDir,
    [string]$SdkRoot = "C:\Program Files (x86)\Windows Kits\10",
    [string]$SdkVersion = "10.0.26100.0",
    # An MSVC tools folder (...\VC\Tools\MSVC\<version>); default: the newest one vswhere finds.
    [string]$VsTools = ""
)
$ErrorActionPreference = "Stop"

# Builds the measuring tools (tools/perf/README.md): 32-bit, static CRT, like the games and the companions.
if ($VsTools -eq "") {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
    $vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    $VsTools = (Get-ChildItem (Join-Path $vs "VC\Tools\MSVC") -Directory | Sort-Object { [version]$_.Name } |
        Select-Object -Last 1).FullName
}
$cl = Join-Path $VsTools "bin\Hostx64\x86\cl.exe"
$inc = @("/I", (Join-Path $VsTools "include"), "/I", (Join-Path $SdkRoot "Include\$SdkVersion\um"),
    "/I", (Join-Path $SdkRoot "Include\$SdkVersion\shared"), "/I", (Join-Path $SdkRoot "Include\$SdkVersion\ucrt"))
$lib = @(("/LIBPATH:" + (Join-Path $VsTools "lib\x86")), ("/LIBPATH:" + (Join-Path $SdkRoot "Lib\$SdkVersion\um\x86")),
    ("/LIBPATH:" + (Join-Path $SdkRoot "Lib\$SdkVersion\ucrt\x86")))
New-Item -ItemType Directory -Force $OutDir | Out-Null
$OutDir = (Resolve-Path $OutDir).Path
& $cl /nologo /LD /O2 /MT /W3 @inc (Join-Path $PSScriptRoot "perfprobe.c") ("/Fo" + (Join-Path $OutDir "perfprobe.obj")) `
    /link @lib ("/OUT:" + (Join-Path $OutDir "perfprobe.dll")) ("/IMPLIB:" + (Join-Path $OutDir "perfprobe.lib")) kernel32.lib user32.lib
if ($LASTEXITCODE) { throw "perfprobe.dll did not build" }
& $cl /nologo /O2 /MT /W3 @inc (Join-Path $PSScriptRoot "inject.c") ("/Fo" + (Join-Path $OutDir "inject.obj")) `
    /link @lib ("/OUT:" + (Join-Path $OutDir "inject.exe")) kernel32.lib
if ($LASTEXITCODE) { throw "inject.exe did not build" }
"built: $OutDir"
