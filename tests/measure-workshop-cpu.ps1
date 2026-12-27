#Requires -Version 7.2
# Read-only check for two open English AE2 CPU screens at 960x600 and GUI scale 2.
# Report unknown headers separately. A missed capture cannot count as a pass.
param(
    [Parameter(Mandatory)][string]$Controller,
    [Parameter(Mandatory)][string]$FirstSocket,
    [Parameter(Mandatory)][string]$SecondSocket,
    [ValidateRange(1, 500)][int]$Samples = 36
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

function Get-CpuHeader([string]$Path) {
    $image = [Drawing.Bitmap]::new($Path)
    try {
        if ($image.Width -ne 960 -or $image.Height -ne 600) {
            throw 'Set both clients to 960x600 with GUI scale 2.'
        }
        $pixels = [Text.StringBuilder]::new()
        for ($y = 126; $y -le 140; $y += 2) {
            for ($x = 444; $x -lt 704; $x += 2) {
                [void]$pixels.Append([int]($image.GetPixel($x, $y).R -lt 120))
            }
        }
        $bytes = [Text.Encoding]::ASCII.GetBytes($pixels.ToString())
        $digest = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes))
        switch ($digest.Substring(0, 12)) {
            '585FCAFFD38C' { 'running' }
            '8F4619F5C179' { 'offline' }
            'B0F093AF91D0' { 'paused' }
            default { 'unknown' }
        }
    } finally {
        $image.Dispose()
    }
}

$paths = @($FirstSocket, $SecondSocket) | ForEach-Object { (Resolve-Path -LiteralPath $_).Path }
if ($paths[0] -eq $paths[1]) { throw 'Use two distinct client control sockets.' }
$frame = Join-Path ([IO.Path]::GetTempPath()) ("cpu-" + [guid]::NewGuid().ToString('N') + ".png")
$clock = [Diagnostics.Stopwatch]::StartNew()
try {
    $rows = for ($i = 0; $i -lt $Samples; $i++) {
        $pair = foreach ($path in $paths) {
            $response = & $Controller --socket $path --timeout 40 screenshot $frame | ConvertFrom-Json
            if ($LASTEXITCODE -ne 0 -or !$response.ok) { throw 'Client screenshot failed.' }
            Get-CpuHeader $frame
            Remove-Item -LiteralPath $frame
        }
        [pscustomobject]@{ ms = $clock.ElapsedMilliseconds; west = $pair[0]; east = $pair[1] }
        Start-Sleep -Milliseconds 67
    }
    ConvertTo-Json -InputObject @($rows)
} finally {
    if (Test-Path -LiteralPath $frame) { Remove-Item -LiteralPath $frame }
}
