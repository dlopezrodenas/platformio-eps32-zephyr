[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$OutputDir,

    # Optional directory containing the pinned archives. Existing archives are
    # always verified and reused, which permits packaging on an offline runner.
    [string]$ArchiveDir,

    # Optional path to 7z.exe or 7zr.exe. If omitted, the script will look for
    # a system 7z and fall back to downloading the portable 7zr.exe extractor.
    [string]$SevenZipPath
)

$ErrorActionPreference = "Stop"

$sdkVersion = "1.0.1"
$releaseUrl = "https://github.com/zephyrproject-rtos/sdk-ng/releases/download/v$sdkVersion"

# Zephyr SDK v1.0.1 only publishes Windows x86_64 assets as .7z archives.
# There are no official .zip or .tar.xz Windows artifacts for this release.
$downloads = @(
    @{
        Name = "zephyr-sdk-1.0.1_windows-x86_64_minimal.7z"
        Hash = "17a557e7c6cea5e5c589508fe45a3f26aca4fa2c6153fe3e7b03aeb4b93fea4b"
    },
    @{
        Name = "toolchain_gnu_windows-x86_64_xtensa-espressif_esp32_zephyr-elf.7z"
        Hash = "53324eb84525498574689e3e30a99d2d3ca37a34bfd323786312f7133ad4d5ef"
    },
    @{
        Name = "toolchain_gnu_windows-x86_64_xtensa-espressif_esp32s2_zephyr-elf.7z"
        Hash = "23d826be2071232169a37592a3545ca84569e1c4dde210735fa9087f6ff43713"
    },
    @{
        Name = "toolchain_gnu_windows-x86_64_xtensa-espressif_esp32s3_zephyr-elf.7z"
        Hash = "a3af742531382e94a378cb3d5f36c11150f54832037ab399ff765c830d5a5901"
    },
    @{
        Name = "toolchain_gnu_windows-x86_64_riscv64-zephyr-elf.7z"
        Hash = "8d816b4452c4e6e08630f7e9837a6cca7d80ec88584e26997f63a4442831003a"
    }
)

function Get-SevenZipExtractor {
    param([string]$PreferredPath)

    if ($PreferredPath -and (Test-Path $PreferredPath)) {
        return (Resolve-Path $PreferredPath).Path
    }

    $system7z = Get-Command "7z" -ErrorAction SilentlyContinue
    if ($system7z) {
        return $system7z.Source
    }

    $toolDir = Join-Path $env:TEMP "platformio-zephyr-sdk-tools"
    $sevenZip = Join-Path $toolDir "7zr.exe"
    if (-not (Test-Path $sevenZip)) {
        New-Item -ItemType Directory -Force -Path $toolDir | Out-Null
        $sevenZipUrl = "https://www.7-zip.org/a/7zr.exe"
        Write-Output "7-Zip not found; downloading portable extractor from $sevenZipUrl ..."
        Invoke-WebRequest -Uri $sevenZipUrl -OutFile $sevenZip -UseBasicParsing
    }
    return $sevenZip
}

function Expand-ArchiveNative {
    param(
        [string]$ArchivePath,
        [string]$DestinationPath,
        [string]$ExtractorPath
    )

    $lower = $ArchivePath.ToLowerInvariant()
    if ($lower -like "*.zip") {
        Expand-Archive -Path $ArchivePath -DestinationPath $DestinationPath -Force
    }
    elseif ($lower -like "*.tar.xz") {
        # Windows 10/11 ships a native tar that handles .tar.xz.
        & tar -xf $ArchivePath -C $DestinationPath
        if ($LASTEXITCODE -ne 0) { throw "tar failed for $ArchivePath" }
    }
    elseif ($lower -like "*.7z") {
        & $ExtractorPath x -y "-o$DestinationPath" $ArchivePath | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "7zr/7z failed for $ArchivePath" }
    }
    else {
        throw "Unsupported archive extension: $ArchivePath"
    }
}

$extractor = Get-SevenZipExtractor -PreferredPath $SevenZipPath
Write-Output "Using 7-Zip extractor: $extractor"

$packageDir = Join-Path $OutputDir "tool-zephyr-sdk"
$downloadDir = Join-Path $OutputDir "downloads"
New-Item -ItemType Directory -Force -Path $packageDir, $downloadDir | Out-Null

if (-not $ArchiveDir) {
    $ArchiveDir = $downloadDir
}
$ArchiveDir = [System.IO.Path]::GetFullPath($ArchiveDir)

foreach ($download in $downloads) {
    $archive = Join-Path $ArchiveDir $download.Name
    $url = "$releaseUrl/$($download.Name)"
    if (-not (Test-Path $archive)) {
        if ($ArchiveDir -ne [System.IO.Path]::GetFullPath($downloadDir)) {
            throw "Pinned archive not found in offline archive directory: $archive"
        }
        Write-Output "Downloading $url ..."
        Invoke-WebRequest -Uri $url -OutFile $archive -UseBasicParsing
    }
    else {
        Write-Output "Reusing pinned archive $archive ..."
    }

    $actualHash = (Get-FileHash -Algorithm SHA256 -Path $archive).Hash.ToLowerInvariant()
    Write-Output "SHA-256: $actualHash"
    if ($actualHash -ne $download.Hash) {
        throw "SHA-256 mismatch for $($download.Name): expected $($download.Hash), got $actualHash"
    }

    $destination = $packageDir
    if ($download.Name -like "toolchain_*") {
        $destination = Join-Path $packageDir "gnu"
        New-Item -ItemType Directory -Force -Path $destination | Out-Null
    }
    Write-Output "Extracting $($download.Name) into $destination ..."
    Expand-ArchiveNative -ArchivePath $archive -DestinationPath $destination -ExtractorPath $extractor

    # The minimal Windows archive contains a versioned top-level directory.
    # PlatformIO packages must expose the SDK root directly so that
    # ZEPHYR_SDK_INSTALL_DIR, host tools and target toolchains share one root.
    if ($download.Name -like "zephyr-sdk-*_minimal.7z") {
        $nestedSdk = Join-Path $packageDir "zephyr-sdk-$sdkVersion"
        Get-ChildItem -LiteralPath $nestedSdk -Force | ForEach-Object {
            Move-Item -LiteralPath $_.FullName -Destination $packageDir -Force
        }
        Remove-Item -LiteralPath $nestedSdk -Force
    }
}

$compilerTargets = @(
    "xtensa-espressif_esp32_zephyr-elf",
    "xtensa-espressif_esp32s2_zephyr-elf",
    "xtensa-espressif_esp32s3_zephyr-elf",
    "riscv64-zephyr-elf"
)
foreach ($compilerTarget in $compilerTargets) {
    $compiler = Join-Path $packageDir "gnu\$compilerTarget\bin\$compilerTarget-gcc.exe"
    if (-not (Test-Path $compiler)) {
        throw "The extracted SDK does not contain $compiler"
    }
    & $compiler --version
}

@{
    name = "tool-zephyr-sdk"
    version = $sdkVersion
    description = "Zephyr SDK $sdkVersion for PlatformIO Espressif Zephyr builds"
    license = "Apache-2.0"
    homepage = "https://github.com/zephyrproject-rtos/sdk-ng"
    repository = @{ type = "git"; url = "https://github.com/zephyrproject-rtos/sdk-ng.git" }
} | ConvertTo-Json | Set-Content -Encoding ASCII (Join-Path $packageDir "package.json")

Write-Output "Prepared $packageDir"
