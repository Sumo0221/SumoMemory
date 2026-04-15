# SumoMemory API Task 安裝腳本
# 使用方式：以系統管理員身份執行 PowerShell，然後執行：
#   .\install_task.ps1

$taskName = "SumoMemory_API"
$taskXml = "C:\butler_sumo\tools\SumoMemory\SumoMemory_API_Task.xml"

Write-Host "=== SumoMemory API 工作排程安裝 ===" -ForegroundColor Cyan

# 檢查 XML 檔案是否存在
if (-not (Test-Path $taskXml)) {
    Write-Host "❌ 找不到 Task XML 檔案: $taskXml" -ForegroundColor Red
    exit 1
}

# 檢查是否有現有的 Task
$existingTask = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue

if ($existingTask) {
    Write-Host "⚠️ 任務已存在，正在移除..." -ForegroundColor Yellow
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
}

# 註冊新任務
Write-Host "📝 正在註冊任務..." -ForegroundColor Cyan
Register-ScheduledTask -Xml (Get-Content $taskXml -Raw) -TaskName $taskName -Force

if ($?) {
    Write-Host "✅ 任務註冊成功！" -ForegroundColor Green
    
    # 立即啟動測試
    Write-Host "🧪 測試啟動中..." -ForegroundColor Cyan
    Start-ScheduledTask -TaskName $taskName
    Start-Sleep -Seconds 3
    
    # 檢查是否正在執行
    $runningTask = Get-ScheduledTask -TaskName $taskName | Get-ScheduledTaskInfo
    
    if ($runningTask.State -eq "Running") {
        Write-Host "✅ API 伺服器正在執行！" -ForegroundColor Green
        Write-Host "   訪問 http://localhost:8000/docs 查看 API 文件" -ForegroundColor Cyan
    } else {
        Write-Host "⚠️ 任務已註冊但未執行，請檢查 Windows Event Viewer" -ForegroundColor Yellow
    }
} else {
    Write-Host "❌ 任務註冊失敗！" -ForegroundColor Red
}

Write-Host ""
Write-Host "=== 管理指令 ===" -ForegroundColor Cyan
Write-Host "查看任務狀態: Get-ScheduledTask -TaskName '$taskName' | Get-ScheduledTaskInfo"
Write-Host "手動啟動:      Start-ScheduledTask -TaskName '$taskName'"
Write-Host "手動停止:      Stop-ScheduledTask -TaskName '$taskName'"
Write-Host "移除任務:      Unregister-ScheduledTask -TaskName '$taskName' -Confirm:`$false"