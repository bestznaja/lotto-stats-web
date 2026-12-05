$r = Invoke-WebRequest -Uri "https://www.sanook.com/news/laolotto/" -UseBasicParsing -TimeoutSec 15
$html = $r.Content

# Extract 4-digit numbers that appear in lottery result blocks (excluding years 2020-2029, 2560-2570, and common CSS/time numbers)
$matches = [regex]::Matches($html, '(?<=>)\s*(\d{4})\s*(?=<)')
$lao4 = @()
foreach ($m in $matches) {
    $val = $m.Groups[1].Value
    if ($val -notmatch '^(202\d|256\d|257\d|1200|0000)$') {
        $lao4 += $val
    }
}

# Deduplicate while preserving order, or keep as draw history
$draws = @()
$idx = 0
foreach ($num in ($lao4 | Select-Object -Unique | Select-Object -First 40)) {
    $idx++
    $draws += [PSCustomObject]@{
        draw_index = $idx
        num4 = $num
        last3 = $num.Substring(1, 3)
        front3 = $num.Substring(0, 3)
        last2 = $num.Substring(2, 2)
    }
}

$draws | ConvertTo-Json -Depth 3 | Out-File -FilePath "C:\Users\besth\.gemini\antigravity\scratch\lotto-stats-web\lao_raw.json" -Encoding UTF8
Write-Output "Fetched $($draws.Count) Lao lottery 4-digit draws"
