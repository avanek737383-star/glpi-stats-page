$hostName = if ($env:COMPUTERNAME) { $env:COMPUTERNAME } else { [System.Net.Dns]::GetHostName() }

while ($true) {
  try {
    $nic = [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object {
      $_.OperationalStatus -eq 'Up' -and ($_.GetIPProperties().GatewayAddresses.Address.IPAddressToString -contains '192.168.0.1')
    } | Select-Object -First 1

    if ($nic) {
      $st = $nic.GetIPStatistics()
      $body = @{
        host = $hostName
        iface = $nic.Name
        rx_bytes = [int64]$st.BytesReceived
        tx_bytes = [int64]$st.BytesSent
      } | ConvertTo-Json -Compress
      $res = Invoke-RestMethod -Uri 'http://192.168.0.202:8104/api/report' -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 1
      if ($res.service -eq 'home-net-clock') {
        Start-Sleep -Seconds 2
        continue
      }
    }
  } catch {}
  Start-Sleep -Seconds 10
}
