$taskName = "SumoMemory_API"
$taskXml = "C:\butler_sumo\tools\SumoMemory\SumoMemory_API_Task.xml"

try {
    $xmlContent = [System.IO.File]::ReadAllText($taskXml, [System.Text.Encoding]::Unicode)
    Register-ScheduledTask -Xml $xmlContent -TaskName $taskName -Force
    Write-Host "SUCCESS"
} catch {
    Write-Host "ERROR: $_"
}