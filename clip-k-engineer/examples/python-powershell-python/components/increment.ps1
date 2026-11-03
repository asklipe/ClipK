$requestText = [Console]::In.ReadToEnd()
$request = ConvertFrom-Json -InputObject $requestText
$result = [int]$request.input + 1
ConvertTo-Json -InputObject $result -Compress
