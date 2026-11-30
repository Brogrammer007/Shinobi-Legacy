# Batch audio conversion with Windows' built-in Media Foundation codecs (WinRT
# MediaTranscoder) - no ffmpeg/lame needed. Windows PowerShell 5.1 only.
#   -Mode decode : every *.mp3 in -InDir  -> *.wav (PCM) in -OutDir
#   -Mode encode : every *.wav in -InDir  -> *.mp3 (44.1 kHz, -Bitrate) in -OutDir
# Existing outputs newer than their input are skipped, so the batch can resume.
param(
  [Parameter(Mandatory)][ValidateSet("decode", "encode")][string]$Mode,
  [Parameter(Mandatory)][string]$InDir,
  [Parameter(Mandatory)][string]$OutDir,
  [int]$Bitrate = 64000,
  [int]$Channels = 1
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$ext = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
$opM = ($ext | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$actM = ($ext | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncActionWithProgress`1' })[0].MakeGenericMethod([double])
function Wait-Op($op, [Type]$type) { $t = $opM.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Media.Transcoding.MediaTranscoder, Windows.Media.Transcoding, ContentType = WindowsRuntime]
[void][Windows.Media.MediaProperties.MediaEncodingProfile, Windows.Media.MediaProperties, ContentType = WindowsRuntime]

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$InDir = (Resolve-Path -LiteralPath $InDir).Path
$OutDir = (Resolve-Path -LiteralPath $OutDir).Path
$folder = Wait-Op ([Windows.Storage.StorageFolder]::GetFolderFromPathAsync($OutDir)) ([Windows.Storage.StorageFolder])
$tc = New-Object Windows.Media.Transcoding.MediaTranscoder
if ($Mode -eq "decode") {
  $src = "*.mp3"; $suffix = ".wav"
  $profile = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateWav([Windows.Media.MediaProperties.AudioEncodingQuality]::High)
  $profile.Audio.SampleRate = 44100
  $profile.Audio.ChannelCount = 1
  $profile.Audio.BitsPerSample = 16
} else {
  $src = "*.wav"; $suffix = ".mp3"
  $profile = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateMp3([Windows.Media.MediaProperties.AudioEncodingQuality]::Medium)
  $profile.Audio.SampleRate = 44100
  $profile.Audio.ChannelCount = $Channels
  $profile.Audio.Bitrate = $Bitrate
}
$ok = 0; $skip = 0; $fail = 0
foreach ($f in Get-ChildItem -LiteralPath $InDir -Filter $src) {
  $outName = [IO.Path]::GetFileNameWithoutExtension($f.Name) + $suffix
  $outPath = Join-Path $OutDir $outName
  if ((Test-Path -LiteralPath $outPath) -and (Get-Item -LiteralPath $outPath).LastWriteTime -ge $f.LastWriteTime) { $skip++; continue }
  try {
    $in = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f.FullName)) ([Windows.Storage.StorageFile])
    $out = Wait-Op ($folder.CreateFileAsync($outName, [Windows.Storage.CreationCollisionOption]::ReplaceExisting)) ([Windows.Storage.StorageFile])
    $prep = Wait-Op ($tc.PrepareFileTranscodeAsync($in, $out, $profile)) ([Windows.Media.Transcoding.PrepareTranscodeResult])
    if (-not $prep.CanTranscode) { throw "$($prep.FailureReason)" }
    $actM.Invoke($null, @($prep.TranscodeAsync())).Wait(-1) | Out-Null
    $ok++
  } catch {
    $fail++
    Write-Host "FAIL $($f.Name): $($_.Exception.Message)"
    Remove-Item -LiteralPath $outPath -ErrorAction SilentlyContinue
  }
}
"$Mode done: $ok converted, $skip skipped, $fail failed"
