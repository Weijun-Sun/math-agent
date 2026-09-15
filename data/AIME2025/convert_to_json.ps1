$ErrorActionPreference = "Stop"

$problemDirectory = $PSScriptRoot
$answers = @{
    I = @("70", "588", "16", "117", "279", "504", "821", "77", "62", "81", "259", "510", "204", "60", "735")
    II = @("468", "49", "82", "106", "336", "293", "237", "610", "149", "907", "113", "19", "248", "104", "240")
}
$subjects = @{
    I = @(
        "数论", "几何", "组合概率", "数论", "组合概率",
        "几何", "组合概率", "几何", "几何", "组合概率",
        "数学分析", "几何", "组合概率", "几何", "数论"
    )
    II = @(
        "几何", "数论", "组合概率", "数学分析", "几何",
        "几何", "组合概率", "组合概率", "数学分析", "组合概率",
        "组合概率", "几何", "数论", "几何", "数学分析"
    )
}

function Get-Difficulty([int] $problemNumber) {
    if ($problemNumber -le 5) { return "中等" }
    if ($problemNumber -le 10) { return "困难" }
    if ($problemNumber -le 13) { return "极难" }
    return "专家级"
}

$idx = 0
$items = foreach ($exam in @("I", "II")) {
    foreach ($problemNumber in 1..15) {
        $idx++
        $fileName = "aime$exam$problemNumber.txt"
        $path = Join-Path $problemDirectory $fileName
        $problem = [System.IO.File]::ReadAllText($path)
        $problem = [regex]::Replace(
            $problem,
            '^\s*\*\*\* Problem Statement \*\*\*\s*',
            ''
        ).Trim()

        [ordered]@{
            idx        = $idx
            subject    = $subjects[$exam][$problemNumber - 1]
            problem    = $problem
            answer     = $answers[$exam][$problemNumber - 1]
            source     = "https://artofproblemsolving.com/wiki/index.php/2025_AIME_${exam}_Problems/Problem_$problemNumber"
            difficulty = Get-Difficulty $problemNumber
        }
    }
}

$jsonLines = $items | ForEach-Object { $_ | ConvertTo-Json -Depth 4 -Compress }
$outputPath = Join-Path $problemDirectory "aime2025.jsonl"
$utf8WithoutBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllLines($outputPath, $jsonLines, $utf8WithoutBom)
