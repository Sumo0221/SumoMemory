[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
Start-Process python -ArgumentList "C:\butler_sumo\tools\SumoMemory\api.py" -WindowStyle Hidden