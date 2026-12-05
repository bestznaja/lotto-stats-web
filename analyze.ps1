$thai = Get-Content "C:\Users\besth\.gemini\antigravity\scratch\lotto-stats-web\thai_raw.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$lao = Get-Content "C:\Users\besth\.gemini\antigravity\scratch\lotto-stats-web\lao_raw.json" -Raw -Encoding UTF8 | ConvertFrom-Json

function Get-TopNumbers($items, $count = 3) {
    $freq = @{}
    $n = $items.Count
    for ($i = 0; $i -lt $n; $i++) {
        $val = [string]$items[$i]
        if ([string]::IsNullOrWhiteSpace($val)) { continue }
        # Weight more recent draws slightly higher (recency weight)
        $weight = 1.0 + (($n - $i) / [Math]::Max($n, 1)) * 0.5
        if (-not $freq.ContainsKey($val)) { $freq[$val] = 0.0 }
        $freq[$val] += $weight
    }
    return @($freq.GetEnumerator() | Sort-Object Value -Descending | Select-Object -First $count | ForEach-Object { $_.Key })
}

# Thai predictions
$thaiFront3All = @()
$thaiBack3All = @()
$thaiBack2All = @()
foreach ($d in $thai) {
    if ($d.last3f) { $thaiFront3All += $d.last3f }
    if ($d.last3b) { $thaiBack3All += $d.last3b }
    if ($d.last2) { $thaiBack2All += $d.last2 }
}

$thaiPred = [PSCustomObject]@{
    front3 = Get-TopNumbers $thaiFront3All 3
    back3  = Get-TopNumbers $thaiBack3All 3
    back2  = Get-TopNumbers $thaiBack2All 3
}

# Lao predictions
$laoFront3All = @($lao | ForEach-Object { $_.front3 })
$laoBack3All  = @($lao | ForEach-Object { $_.last3 })
$laoBack2All  = @($lao | ForEach-Object { $_.last2 })

$laoPred = [PSCustomObject]@{
    front3 = Get-TopNumbers $laoFront3All 3
    back3  = Get-TopNumbers $laoBack3All 3
    back2  = Get-TopNumbers $laoBack2All 3
}

$thaiSorted = $thai | Sort-Object date -Descending
$oldestDate = ($thaiSorted | Select-Object -Last 1).date
$newestDate = ($thaiSorted | Select-Object -First 1).date

$output = [PSCustomObject]@{
    generated_at = (Get-Date -Format "yyyy-MM-dd HH:mm:ss")
    thai = [PSCustomObject]@{
        total_draws = $thai.Count
        date_range = "$oldestDate ถึง $newestDate"
        predictions = $thaiPred
        recent = @($thaiSorted | Select-Object -First 10)
    }
    lao = [PSCustomObject]@{
        total_draws = $lao.Count
        predictions = $laoPred
        recent = @($lao | Select-Object -First 10)
    }
}

$output | ConvertTo-Json -Depth 6 | Out-File -FilePath "C:\Users\besth\.gemini\antigravity\scratch\lotto-stats-web\data.json" -Encoding UTF8
Write-Output "=== THAI PREDICTIONS ==="
Write-Output ("Front 3: " + ($thaiPred.front3 -join ", "))
Write-Output ("Back 3 : " + ($thaiPred.back3 -join ", "))
Write-Output ("Back 2 : " + ($thaiPred.back2 -join ", "))
Write-Output "=== LAO PREDICTIONS ==="
Write-Output ("Front 3: " + ($laoPred.front3 -join ", "))
Write-Output ("Back 3 : " + ($laoPred.back3 -join ", "))
Write-Output ("Back 2 : " + ($laoPred.back2 -join ", "))
