# Converts WAV to MP3 with Windows' built-in Media Foundation MP3 encoder
# (WinRT MediaTranscoder), so no ffmpeg/lame download is needed.
# Must run in Windows PowerShell 5.1 (powershell.exe), which can load WinRT types.
# Usage: powershell.exe -NoProfile -ExecutionPolicy Bypass -File to_mp3.ps1 <in.wav> <out.mp3>
param([Parameter(Mandatory)][string]$In, [Parameter(Mandatory)][string]$Out)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$ext = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
function Wait-Op($op, [Type]$type) {
  $m = ($ext | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0].MakeGenericMethod($type)
  $t = $m.Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result
}
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Media.Transcoding.MediaTranscoder, Windows.Media.Transcoding, ContentType = WindowsRuntime]
[void][Windows.Media.MediaProperties.MediaEncodingProfile, Windows.Media.MediaProperties, ContentType = WindowsRuntime]

$In = (Resolve-Path -LiteralPath $In).Path
$outDir = [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($Out))
$src = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($In)) ([Windows.Storage.StorageFile])
$folder = Wait-Op ([Windows.Storage.StorageFolder]::GetFolderFromPathAsync($outDir)) ([Windows.Storage.StorageFolder])
$dst = Wait-Op ($folder.CreateFileAsync([IO.Path]::GetFileName($Out), [Windows.Storage.CreationCollisionOption]::ReplaceExisting)) ([Windows.Storage.StorageFile])
$profile = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateMp3([Windows.Media.MediaProperties.AudioEncodingQuality]::High)
$profile.Audio.SampleRate = 44100   # the original game sounds are 44.1 kHz; Flash prefers it
$profile.Audio.Bitrate = 160000
$tc = New-Object Windows.Media.Transcoding.MediaTranscoder
$prep = Wait-Op ($tc.PrepareFileTranscodeAsync($src, $dst, $profile)) ([Windows.Media.Transcoding.PrepareTranscodeResult])
if (-not $prep.CanTranscode) { throw "Cannot transcode $In : $($prep.FailureReason)" }
$m = ($ext | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncActionWithProgress`1' })[0].MakeGenericMethod([double])
$m.Invoke($null, @($prep.TranscodeAsync())).Wait(-1) | Out-Null
"{0} -> {1} ({2:N0} KB)" -f (Split-Path -Leaf $In), (Split-Path -Leaf $Out), ((Get-Item -LiteralPath $Out).Length / 1KB)
