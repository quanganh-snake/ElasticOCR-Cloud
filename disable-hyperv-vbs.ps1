$ErrorActionPreference = 'Stop'

$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'This script must be run as Administrator.'
}

$root = 'D:\Installers\ElasticOCR'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backupDir = Join-Path $root "pre-hyperv-vbs-$stamp"
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
$logPath = Join-Path $backupDir 'disable-hyperv-vbs.log'
Start-Transcript -LiteralPath $logPath -Force

try {
    Write-Host "Saving current Windows virtualization state to $backupDir"

    Get-WindowsOptionalFeature -Online |
        Where-Object FeatureName -match 'Hyper-V|VirtualMachinePlatform|HypervisorPlatform|Containers-DisposableClientVM' |
        Select-Object FeatureName, State |
        ConvertTo-Json -Depth 3 |
        Set-Content -LiteralPath (Join-Path $backupDir 'windows-features-before.json') -Encoding UTF8

    & bcdedit.exe /enum all | Set-Content -LiteralPath (Join-Path $backupDir 'bcdedit-before.txt') -Encoding UTF8

    $registryKeys = @(
        'HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard',
        'HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity',
        'HKLM\SYSTEM\CurrentControlSet\Control\Lsa'
    )
    foreach ($key in $registryKeys) {
        $safeName = ($key -replace '[\\:]', '_') + '.reg'
        $exportPath = Join-Path $backupDir $safeName
        $export = Start-Process -FilePath 'reg.exe' -ArgumentList @('export', $key, $exportPath, '/y') -WindowStyle Hidden -Wait -PassThru
        if ($export.ExitCode -ne 0) {
            Write-Host "Registry key not present or could not be exported: $key"
        }
    }

    $features = @(
        'Microsoft-Hyper-V-All',
        'VirtualMachinePlatform',
        'HypervisorPlatform',
        'Containers-DisposableClientVM'
    )
    foreach ($feature in $features) {
        $state = Get-WindowsOptionalFeature -Online -FeatureName $feature -ErrorAction SilentlyContinue
        if ($state -and $state.State -ne 'Disabled') {
            Write-Host "Disabling Windows feature: $feature"
            Disable-WindowsOptionalFeature -Online -FeatureName $feature -NoRestart | Out-Host
        } else {
            Write-Host "Feature already disabled or unavailable: $feature"
        }
    }

    New-Item -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard' -Force | Out-Null
    New-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard' -Name EnableVirtualizationBasedSecurity -PropertyType DWord -Value 0 -Force | Out-Null

    $hvciPath = 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity'
    New-Item -Path $hvciPath -Force | Out-Null
    New-ItemProperty -Path $hvciPath -Name Enabled -PropertyType DWord -Value 0 -Force | Out-Null

    New-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa' -Name LsaCfgFlags -PropertyType DWord -Value 0 -Force | Out-Null

    Write-Host 'Disabling hypervisor launch at boot'
    & bcdedit.exe /set '{current}' hypervisorlaunchtype off
    if ($LASTEXITCODE -ne 0) {
        throw "bcdedit failed with exit code $LASTEXITCODE"
    }

    Get-WindowsOptionalFeature -Online |
        Where-Object FeatureName -match 'Hyper-V|VirtualMachinePlatform|HypervisorPlatform|Containers-DisposableClientVM' |
        Select-Object FeatureName, State |
        Format-Table -AutoSize | Out-String | Tee-Object -FilePath (Join-Path $backupDir 'windows-features-after.txt') | Out-Host

    Write-Host "Changes completed. Backup and log: $backupDir"
    Write-Host 'Windows will restart in 60 seconds. Run shutdown /a from an Administrator terminal to cancel.'
    & shutdown.exe /r /t 60 /c 'Restarting to apply Hyper-V/VBS changes for ElasticOCR nested KVM.'
}
finally {
    Stop-Transcript
}
