$ErrorActionPreference = 'Stop'
$ResultPath = 'D:\Installers\ElasticOCR\vmnet8-mtu-result.txt'

Set-NetIPInterface `
    -InterfaceAlias 'VMware Network Adapter VMnet8' `
    -AddressFamily IPv4 `
    -NlMtuBytes 1500

Restart-Service -Name 'VMware NAT Service' -Force

Get-NetIPInterface `
    -InterfaceAlias 'VMware Network Adapter VMnet8' `
    -AddressFamily IPv4 |
    Select-Object InterfaceAlias, NlMtu, ConnectionState |
    Format-List |
    Out-File -LiteralPath $ResultPath -Encoding utf8
