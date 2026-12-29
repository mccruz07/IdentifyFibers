#Requires -Version 5.1
# Run from the extracted package with the installed CellProfiler executable.
# powershell.exe -NoProfile -File .\tools\check_app.ps1 -Executable 'C:\path to\CellProfiler.exe'
# Exit 0 = reference object tables, 1 = failure, 2 = same counts but different bytes.
param(
    [Parameter(Position = 0)]
    [string] $Executable
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

function New-IdentifyFibersCheckDirectory {
    # The Images filter excludes any input directory below a dot-prefixed parent.
    foreach ($base in @((Get-Location).ProviderPath, [System.IO.Path]::GetTempPath())) {
        if (-not $base -or $base -match '(^|[\\/])\.') { continue }
        try {
            $name = 'IdentifyFibers-check.' + [System.Guid]::NewGuid().ToString('N').Substring(0, 10)
            $path = Join-Path -Path $base -ChildPath $name
            return [System.IO.Directory]::CreateDirectory($path).FullName
        } catch {
            Write-Verbose "Cannot create a results folder in $base."
        }
    }
    throw 'Choose a writable folder without dot-prefixed parents and run the check again.'
}

try {
    $root = [System.IO.Directory]::GetParent($PSScriptRoot).FullName
    if ([string]::IsNullOrWhiteSpace($Executable) -or
        -not (Test-Path -LiteralPath $Executable -PathType Leaf -ErrorAction SilentlyContinue)) {
        throw "CellProfiler executable not found. Supply the full path to CellProfiler.exe with -Executable."
    }
    $app = (Get-Item -LiteralPath $Executable -Force).FullName
    $plugin = Join-Path -Path $root -ChildPath 'active_plugins'
    $source = Join-Path -Path $root -ChildPath 'demo/candidate_reference.json'
    $reference = Get-Content -LiteralPath $source -Raw -Encoding UTF8 | ConvertFrom-Json
    $results = New-IdentifyFibersCheckDirectory
} catch {
    [System.Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}

Write-Output "Results and logs: $results"
$status = 0
foreach ($id in @('2D_demo', '2D_ridge', '3D_continuity')) {
    $job = Join-Path -Path $results -ChildPath $id
    try {
        if ($id -eq '3D_continuity') {
            $fixture = 'demo/fiber_phantom.ome.tif'
            $feature = 'Fiber3D_PathLength_um'
        } else {
            $fixture = 'tests/fixtures/2B_D9_ROI2.tif'
            $feature = 'Fiber_CenterlineLength'
        }
        $expected = $reference.$id.counts[0]
        $pipeline = Join-Path -Path $root -ChildPath "demo/Fiber$id.cppipe"
        $inDir = [System.IO.Directory]::CreateDirectory((Join-Path -Path $job -ChildPath 'input')).FullName
        $outDir = [System.IO.Directory]::CreateDirectory((Join-Path -Path $job -ChildPath 'output')).FullName
        Copy-Item -LiteralPath (Join-Path -Path $root -ChildPath $fixture) -Destination $inDir

        # PS 5.1 joins ArgumentList elements with spaces. Quote each complete path.
        $arguments = '-c -r "--plugins-directory={0}" -p "{1}" -i "{2}" -o "{3}"' -f $plugin, $pipeline, $inDir, $outDir
        $options = @{
            FilePath = $app
            ArgumentList = $arguments
            WorkingDirectory = $job
            RedirectStandardOutput = Join-Path -Path $job -ChildPath 'cli.log'
            RedirectStandardError = Join-Path -Path $job -ChildPath 'cli.stderr.log'
        }
        $child = Start-Process @options -Wait -PassThru
        if ($child.ExitCode -ne 0) { throw "CellProfiler exited with code $($child.ExitCode)." }

        $table = Join-Path -Path $outDir -ChildPath 'Fibers.csv'
        $objects = @(Import-Csv -LiteralPath $table -Encoding UTF8)
        $images = @(Import-Csv -LiteralPath (Join-Path -Path $outDir -ChildPath 'Image.csv') -Encoding UTF8)
        if ($images.Count -ne 1 -or $images[0].ImageNumber -ne '1' -or
            $images[0].Count_Fibers -ne "$expected" -or $objects.Count -ne $expected) {
            throw "Expected one image and $expected fibers, found $($objects.Count) object rows."
        }
        $errors = @($images[0].PSObject.Properties | Where-Object { $_.Name -like 'ModuleError_*' })
        if (-not $errors.Count -or ($errors | Where-Object { $_.Value -ne '0' })) {
            throw 'Check module errors in Image.csv.'
        }
        if ($objects[0].PSObject.Properties.Name -notcontains $feature) { throw "Missing $feature." }
        $digest = (Get-FileHash -LiteralPath $table -Algorithm SHA256).Hash.ToLowerInvariant()
        Write-Output "${id}: $($objects.Count) objects (reference $expected)"
        Write-Output "SHA-256 $digest"
        if ($digest -eq $reference.$id.sha256) {
            Write-Output 'Fibers.csv matches the Linux reference.'
        } else {
            Write-Output 'Check the measurements. CSV bytes differ from the Linux reference.'
            if ($status -eq 0) { $status = 2 }
        }
    } catch {
        [System.Console]::Error.WriteLine("${id}: $($_.Exception.Message) Inspect logs in $job")
        $status = 1
    }
}
if ($status -eq 2) {
    $compare = Join-Path -Path $root -ChildPath 'tools/compare_exports.py'
    Write-Output ('Optional numeric comparison (Python 3): python "{0}" "{1}"' -f $compare, $results)
}
exit $status
