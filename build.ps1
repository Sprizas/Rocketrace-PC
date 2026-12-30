# Windows build and distribution gate. Run from a non-elevated PowerShell.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$root = $PSScriptRoot
$work = Join-Path $root 'build'
$dist = Join-Path $root 'dist'
New-Item -ItemType Directory -Force $work,$dist | Out-Null
function Get-VerifiedTool($name,$url,$sha) {
    $file = "$work\$name.zip"
    if (!(Test-Path $file)) {
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $file
    }
    if ((Get-FileHash $file -Algorithm SHA256).Hash -ne $sha) { throw "Invalid checksum: $name" }
    Expand-Archive -Path $file -DestinationPath "$work\$name" -Force
}
function Invoke-Checked($exe,$arguments,$seconds=120) {
    $process = Start-Process -FilePath $exe -ArgumentList $arguments -PassThru -NoNewWindow -WorkingDirectory $root
    if (!$process.WaitForExit($seconds*1000)) {
        $process.Kill()
        throw "$exe timed out"
    }
    if ($process.ExitCode -ne 0) { throw "$exe exited $($process.ExitCode)" }
}
Get-VerifiedTool 'ahk' 'https://github.com/AutoHotkey/AutoHotkey/releases/download/v2.0.36/AutoHotkey_2.0.36.zip' '1ee596f7ea09bef288de4576148b870ffc4a87927450efb0756e253d73fb545f'
Get-VerifiedTool 'compiler' 'https://github.com/AutoHotkey/Ahk2Exe/releases/download/Ahk2Exe1.1.37.02a2/Ahk2Exe1.1.37.02a2.zip' 'c29b8c3a5124850d79fc9e66e2ca79677c377d7f31631ad3022ba159c5d9e3be'
$ahk = "$work\ahk\AutoHotkey64.exe"
$compiler = "$work\compiler\Ahk2Exe.exe"
$exe = "$dist\RocketRacePC.exe"
foreach ($path in @("$work\results.txt","$dist\self-test.ok","$dist\failure.log",$exe,"$work\Pixels.dll")) {
    if (Test-Path $path) { Remove-Item -LiteralPath $path }
}
$gxx = Get-Command g++.exe -ErrorAction SilentlyContinue
if ($gxx -and ((& $gxx.Source -dumpmachine) -match 'x86_64-w64-mingw32')) {
    & $gxx.Source -std=c++17 -O3 -static -s -shared native/pixels.cpp -o build/Pixels.dll
} else {
    $vswhere = [Environment]::GetFolderPath('ProgramFilesX86') + '\Microsoft Visual Studio\Installer\vswhere.exe'
    $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (!$vs) { throw 'Use an x64 Visual Studio C++ or MinGW-w64 development environment.' }
    $bat = "@call " + [char]34 + $vs + '\VC\Auxiliary\Build\vcvars64.bat' + [char]34 + [Environment]::NewLine + 'cl /nologo /std:c++17 /EHsc /O2 /MT /LD native\pixels.cpp /Fo:build\pixels.obj /link /OUT:build\Pixels.dll /IMPLIB:build\Pixels.lib'
    Set-Content "$work\native.cmd" $bat -Encoding Ascii
    & "$work\native.cmd"
}
if ($LASTEXITCODE -ne 0 -or !(Test-Path "$work\Pixels.dll")) { throw 'Native pixel helper build failed' }
try {
    Invoke-Checked $ahk '/ErrorStdOut=UTF-8 tests\Run.ahk --desktop'
} finally {
    if (Test-Path "$work\results.txt") { Get-Content "$work\results.txt" }
}
if (!(Test-Path "$work\results.txt") -or !((Get-Content "$work\results.txt" -Raw) -match '\d+ assertions, 0 failed')) {
    throw 'Test suite did not complete'
}
Invoke-Checked $compiler ('/in "{0}\RocketRacePC.ahk" /out "{1}" /base "{2}" /compress 0 /silent verbose' -f $root,$exe,$ahk)
$bytes = (Get-Item $exe).Length
Write-Host "RocketRacePC.exe $bytes bytes"
if ($bytes -gt 5000000 -or $bytes -lt 100000) { throw "Executable size gate failed ($bytes)" }
$pe = [IO.File]::ReadAllBytes($exe)
if ([BitConverter]::ToUInt16($pe,0) -ne 0x5a4d -or [BitConverter]::ToUInt16($pe,([BitConverter]::ToInt32($pe,60)+4)) -ne 0x8664) {
    throw 'Invalid x64 executable'
}
try {
    Invoke-Checked $exe ('--self-test "{0}\tests\fixtures\twelve.jpg"' -f $root) 30
} finally {
    if (Test-Path "$dist\failure.log") { Get-Content "$dist\failure.log" }
}
if (!(Test-Path "$dist\self-test.ok")) { throw 'Missing packaged smoke test marker' }
Remove-Item "$dist\self-test.ok"
Copy-Item README.md,VALIDATION.md,INSTALL.md,TROUBLESHOOTING.md -Destination $dist -Force
Copy-Item "$work\ahk\license.txt" "$dist\AutoHotkey-license.txt" -Force
Copy-Item "$work\results.txt" "$dist\Tests.txt" -Force
"RocketRacePC.exe $bytes bytes" | Add-Content "$dist\Tests.txt" -Encoding UTF8
Compress-Archive -Path RocketRacePC.ahk,assets,src,native,tests,tools,build.ps1,build.bat,launch.bat,replay.bat,*.md,"$dist\AutoHotkey-license.txt" -DestinationPath "$dist\RocketRacePC-V2.0-source.zip" -Force
Compress-Archive -Path $exe,"$dist\*.md","$dist\Tests.txt","$dist\AutoHotkey-license.txt" -DestinationPath "$dist\RocketRacePC-V2.0-Windows-x64.zip" -Force
Get-ChildItem "$dist\*.exe","$dist\*.zip","$dist\*.md","$dist\*.txt" | Where-Object Name -ne 'SHA256SUMS.txt' | ForEach-Object {
    (Get-FileHash $_.FullName).Hash.ToLowerInvariant() + '  ' + $_.Name
} | Set-Content "$dist\SHA256SUMS.txt" -Encoding Ascii
