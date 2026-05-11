$ErrorActionPreference = 'Stop'
try {
    $tcp = New-Object System.Net.Sockets.TcpClient
    $tcp.Connect('smtp.internet.ru', 465)
    $ssl = New-Object System.Net.Security.SslStream($tcp.GetStream())
    $ssl.AuthenticateAsClient('smtp.internet.ru')
    Write-Host 'SSL OK'
    $ssl.Close()
    $tcp.Close()
} catch {
    Write-Host ('FAIL: ' + $_.Exception.Message)
}
