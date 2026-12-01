param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath,
    [Parameter(Mandatory = $true)]
    [string]$OutputPath
)

$resolvedInput = (Resolve-Path -LiteralPath $InputPath).Path
$resolvedOutput = [System.IO.Path]::GetFullPath($OutputPath)
$outputDirectory = [System.IO.Path]::GetDirectoryName($resolvedOutput)
[System.IO.Directory]::CreateDirectory($outputDirectory) | Out-Null

$word = $null
$document = $null
$previousAutomationSecurity = $null
try {
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $previousAutomationSecurity = $word.AutomationSecurity
    $word.AutomationSecurity = 3
    $document = $word.Documents.Open($resolvedInput, $false, $true)
    $text = $document.Content.Text -replace "`r`n", "`n" -replace "`r", "`n"
    $text = $text -replace "`a", "`n"
    [System.IO.File]::WriteAllText(
        $resolvedOutput,
        $text.Trim() + "`n",
        [System.Text.UTF8Encoding]::new($false)
    )
}
finally {
    if ($null -ne $document) {
        $document.Close($false)
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($document) | Out-Null
    }
    if ($null -ne $word) {
        if ($null -ne $previousAutomationSecurity) {
            $word.AutomationSecurity = $previousAutomationSecurity
        }
        $word.Quit()
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
