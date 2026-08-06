[CmdletBinding()]
param(
    [string]$BoardsDir = (Join-Path $PSScriptRoot "..\..\platforms\espressif32\boards")
)

$ErrorActionPreference = "Stop"
$targets = @{
    esp32 = "esp32_devkitc/esp32/procpu"
    esp32s2 = "esp32s2_saola/esp32s2"
    esp32s3 = "esp32s3_devkitc/esp32s3/procpu"
    esp32c3 = "esp32c3_devkitc/esp32c3"
    esp32c6 = "esp32c6_devkitc/esp32c6/hpcore"
}

$updated = 0
foreach ($file in Get-ChildItem -LiteralPath $BoardsDir -File -Filter "*.json" | Sort-Object Name) {
    $manifest = Get-Content -Raw -Encoding UTF8 $file.FullName | ConvertFrom-Json
    $mcu = [string]$manifest.build.mcu
    if (-not $targets.ContainsKey($mcu)) { throw "No Zephyr target for $($file.BaseName): $mcu" }

    if ($manifest.build.PSObject.Properties.Name -contains "zephyr") {
        $manifest.build.zephyr.variant = $targets[$mcu]
    } else {
        $manifest.build | Add-Member -NotePropertyName zephyr -NotePropertyValue ([ordered]@{ variant = $targets[$mcu] })
    }
    $frameworks = @($manifest.frameworks)
    if ("zephyr" -notin $frameworks) { $frameworks += "zephyr" }
    $manifest.frameworks = $frameworks

    $json = $manifest | ConvertTo-Json -Depth 20
    [IO.File]::WriteAllText($file.FullName, $json + "`n", [Text.UTF8Encoding]::new($false))
    $updated++
}

Write-Output "Zephyr enabled in $updated board manifests"
