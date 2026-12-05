$results = @()
$years = 2026..2016

foreach ($y in $years) {
    foreach ($m in 12..1) {
        if ($y -eq 2026 -and $m -gt 12) { continue }
        $mStr = $m.ToString("00")
        foreach ($d in @("16", "01")) {
            if ($y -eq 2026 -and $m -eq 12 -and $d -eq "16") { continue }
            $body = "{`"date`":`"$d`",`"month`":`"$mStr`",`"year`":`"$y`"}"
            try {
                $r = Invoke-RestMethod -Uri "https://www.glo.or.th/api/checking/getLotteryResult" -Method Post -ContentType "application/json" -Body $body -TimeoutSec 5
                if ($r.status -eq $true -and $r.response.result -ne $null -and $r.response.result.data.first.number.Count -gt 0) {
                    $res = $r.response.result
                    $results += [PSCustomObject]@{
                        date = $res.date
                        first = $res.data.first.number[0].value
                        last2 = $res.data.last2.number[0].value
                        last3f = @($res.data.last3f.number | ForEach-Object { $_.value })
                        last3b = @($res.data.last3b.number | ForEach-Object { $_.value })
                    }
                }
            } catch {
                # skip missing dates
            }
        }
    }
}

$results | ConvertTo-Json -Depth 4 | Out-File -FilePath "C:\Users\besth\.gemini\antigravity\scratch\lotto-stats-web\thai_raw.json" -Encoding UTF8
Write-Output "Fetched $($results.Count) Thai lottery draws"
