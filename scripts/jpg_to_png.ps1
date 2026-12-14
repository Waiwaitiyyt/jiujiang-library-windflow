# Convert every .jpg in a folder to .png with GDI+ (the STAR-bundled Pillow has no JPEG decoder).
param([Parameter(Mandatory = $true)][string]$Dir)
Add-Type -AssemblyName System.Drawing
Get-ChildItem -Path $Dir -Filter *.jpg | ForEach-Object {
    $png = [System.IO.Path]::ChangeExtension($_.FullName, '.png')
    if (-not (Test-Path $png)) {
        $img = [System.Drawing.Image]::FromFile($_.FullName)
        try { $img.Save($png, [System.Drawing.Imaging.ImageFormat]::Png) } finally { $img.Dispose() }
    }
}
