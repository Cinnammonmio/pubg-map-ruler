# ออกเวอร์ชันใหม่: แก้ VERSION ใน pubg_ruler.pyw -> commit + push -> รัน .\release.ps1
# สร้าง exe, คำนวณ sha256, แล้วอัปโหลดเป็น GitHub Release (โปรแกรมของเพื่อนจะอัปเดตเองตอนเปิดครั้งถัดไป)
Set-Location $PSScriptRoot
$ver = (Select-String -Path pubg_ruler.pyw -Pattern '^VERSION = "(.+)"').Matches[0].Groups[1].Value
Write-Host "Building v$ver ..."
# PyInstaller เขียนข้อความลง stderr -> ใช้ cmd /c รวม stderr แล้วเช็ค exit code แทน
cmd /c "python -m PyInstaller --onefile --noconsole --name PUBG_Map_Ruler --distpath dist --workpath `"%TEMP%\pubg_ruler_build`" --specpath `"%TEMP%\pubg_ruler_build`" --log-level WARN pubg_ruler.pyw 2>&1"
if ($LASTEXITCODE -ne 0) { Write-Error "build failed"; exit 1 }
$exe = "dist\PUBG_Map_Ruler.exe"
$hash = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLower()
[IO.File]::WriteAllText("$PSScriptRoot\dist\PUBG_Map_Ruler.exe.sha256", "$hash  PUBG_Map_Ruler.exe`n")
Write-Host "sha256: $hash"
gh release create "v$ver" $exe "dist\PUBG_Map_Ruler.exe.sha256" --title "v$ver" --notes "PUBG Map Ruler v$ver"
if ($LASTEXITCODE -ne 0) { Write-Error "release failed"; exit 1 }
