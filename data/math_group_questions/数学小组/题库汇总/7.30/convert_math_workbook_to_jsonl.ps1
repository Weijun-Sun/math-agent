$ErrorActionPreference = 'Stop'

$inputFiles = @(Get-ChildItem -LiteralPath $PSScriptRoot -File -Filter '*_fixed.xlsx')
if ($inputFiles.Count -ne 1) {
    throw "Expected one *_fixed.xlsx file, found $($inputFiles.Count)."
}

$inputPath = $inputFiles[0].FullName
$outputPath = [System.IO.Path]::ChangeExtension($inputPath, '.jsonl')
$excelApp = $null
$workbook = $null
$dataSheet = $null
$usedRange = $null

try {
    $excelApp = New-Object -ComObject Excel.Application
    $excelApp.Visible = $false
    $excelApp.DisplayAlerts = $false
    $workbook = $excelApp.Workbooks.Open($inputPath, 0, $true)

    $largestRowCount = 0
    foreach ($candidateSheet in $workbook.Worksheets) {
        $candidateRange = $candidateSheet.UsedRange
        if ($candidateRange.Rows.Count -gt $largestRowCount) {
            $largestRowCount = $candidateRange.Rows.Count
            $dataSheet = $candidateSheet
        }
        [void][Runtime.InteropServices.Marshal]::ReleaseComObject($candidateRange)
    }

    if (-not $dataSheet) {
        throw 'No worksheet with data was found.'
    }

    $usedRange = $dataSheet.UsedRange
    if ($usedRange.Columns.Count -lt 12) {
        throw "The data sheet has only $($usedRange.Columns.Count) columns; expected at least 12."
    }

    $values = $usedRange.Value2
    $outputLines = [System.Collections.Generic.List[string]]::new()
    $index = 0

    for ($row = 2; $row -le $usedRange.Rows.Count; $row++) {
        $problem = [string]$values[$row, 11]
        if ([string]::IsNullOrWhiteSpace($problem)) {
            continue
        }

        $answer = [string]$values[$row, 12]
        $subject = [string]$values[$row, 2]
        if ([string]::IsNullOrWhiteSpace($answer)) {
            throw "Missing answer at worksheet row $row."
        }
        if ([string]::IsNullOrWhiteSpace($subject)) {
            throw "Missing subject at worksheet row $row."
        }

        $record = [ordered]@{
            idx = $index
            problem = $problem
            answer = $answer
            subject = $subject
            source = 'math_kb'
        }
        $outputLines.Add(([pscustomobject]$record | ConvertTo-Json -Compress -Depth 20))
        $index++
    }

    [System.IO.File]::WriteAllLines($outputPath, $outputLines, [System.Text.UTF8Encoding]::new($false))
    Write-Output "Created $outputPath with $index records."
}
finally {
    if ($workbook) {
        $workbook.Close($false)
    }
    if ($excelApp) {
        $excelApp.Quit()
    }
    foreach ($comObject in @($usedRange, $dataSheet, $workbook, $excelApp)) {
        if ($comObject) {
            try {
                [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($comObject)
            }
            catch {
            }
        }
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
