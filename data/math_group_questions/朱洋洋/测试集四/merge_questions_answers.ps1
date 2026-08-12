$ErrorActionPreference = 'Stop'

$datasetDir = $PSScriptRoot
$questionFiles = @(Get-ChildItem -LiteralPath $datasetDir -Recurse -File -Filter 'hardest_1500_questions_blind.jsonl')
$answerFiles = @(Get-ChildItem -LiteralPath $datasetDir -Recurse -File -Filter 'hardest_1500_gold.jsonl')
$outputPath = Join-Path $datasetDir 'hardest_1500_combined.jsonl'

if ($questionFiles.Count -ne 1) {
    throw "Expected one question file, found $($questionFiles.Count)."
}
if ($answerFiles.Count -ne 1) {
    throw "Expected one answer file, found $($answerFiles.Count)."
}

$questionPath = $questionFiles[0].FullName
$answerPath = $answerFiles[0].FullName

$questions = @(Get-Content -LiteralPath $questionPath -Encoding UTF8 | ForEach-Object { $_ | ConvertFrom-Json })
$answers = @(Get-Content -LiteralPath $answerPath -Encoding UTF8 | ForEach-Object { $_ | ConvertFrom-Json })
$answersById = @{}

foreach ($answerRecord in $answers) {
    if ($answersById.ContainsKey($answerRecord.id)) {
        throw "Duplicate answer id: $($answerRecord.id)"
    }
    $answersById[$answerRecord.id] = $answerRecord
}

$seenQuestionIds = @{}
$outputLines = foreach ($questionRecord in $questions) {
    if ($seenQuestionIds.ContainsKey($questionRecord.id)) {
        throw "Duplicate question id: $($questionRecord.id)"
    }
    $seenQuestionIds[$questionRecord.id] = $true

    if (-not $answersById.ContainsKey($questionRecord.id)) {
        throw "Missing answer for question id: $($questionRecord.id)"
    }

    $mergedRecord = [ordered]@{}
    foreach ($property in $questionRecord.PSObject.Properties) {
        $mergedRecord[$property.Name] = $property.Value
    }
    foreach ($property in $answersById[$questionRecord.id].PSObject.Properties) {
        if ($property.Name -ne 'id') {
            $mergedRecord[$property.Name] = $property.Value
        }
    }

    [pscustomobject]$mergedRecord | ConvertTo-Json -Compress -Depth 100
}

$unmatchedAnswerIds = @($answersById.Keys | Where-Object { -not $seenQuestionIds.ContainsKey($_) })
if ($unmatchedAnswerIds.Count -gt 0) {
    throw "Answers without questions: $($unmatchedAnswerIds -join ', ')"
}

[System.IO.File]::WriteAllLines($outputPath, $outputLines, [System.Text.UTF8Encoding]::new($false))
Write-Output "Created $outputPath with $($outputLines.Count) records."
