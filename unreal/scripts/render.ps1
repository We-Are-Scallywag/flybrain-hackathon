# Headless capture of a LevelSequence + ffmpeg mux to MP4.
#
# Usage:
#   ./render.ps1 -SeqName connectome
#   ./render.ps1 -SeqName baseline -ResX 1280 -ResY 720

param(
    [Parameter(Mandatory = $true)] [string]$SeqName,
    [int]$ResX = 1920,
    [int]$ResY = 1080,
    [int]$Fps = 30
)

$Repo = (Resolve-Path "$PSScriptRoot/../..").Path
$Project = Join-Path $Repo "unreal/FlyNoseSim/FlyNoseSim.uproject"
$Editor = "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$FFmpeg = "C:\Users\brian\ffmpeg\ffmpeg-master-latest-win64-gpl-shared\bin\ffmpeg.exe"

$FrameDir = Join-Path $Repo ("unreal/renders/" + $SeqName + "_frames")
$OutMp4 = Join-Path $Repo ("unreal/renders/" + $SeqName + ".mp4")

if (Test-Path $FrameDir) { Remove-Item -Recurse -Force $FrameDir }
New-Item -ItemType Directory -Force -Path $FrameDir | Out-Null

$Map = "/Game/Maps/Venue"
$Seq = "/Game/Sequences/$SeqName"

# Classic sequencer capture (simpler + robust vs Movie Render Queue for first pass).
$Args = @(
    "`"$Project`"",
    $Map,
    "-game",
    "-MovieSceneCaptureType=/Script/MovieSceneCapture.AutomatedLevelSequenceCapture",
    "-LevelSequence=`"$Seq`"",
    "-MovieFolder=`"$FrameDir`"",
    "-MovieFormat=PNG",
    "-MovieFrameRate=$Fps",
    "-MovieCinematicMode=yes",
    "-NoLoadingScreen",
    "-NoScreenMessages",
    "-NoVSync",
    "-ResX=$ResX",
    "-ResY=$ResY",
    "-ForceRes",
    "-windowed",
    "-unattended"
)

Write-Host ">>> capture $SeqName at ${ResX}x${ResY} @ ${Fps} fps"
& $Editor @Args
if ($LASTEXITCODE -ne 0) {
    Write-Error "UE capture exited $LASTEXITCODE"; exit $LASTEXITCODE
}

$Pngs = Get-ChildItem -Path $FrameDir -Filter "*.png" | Sort-Object Name
if ($Pngs.Count -eq 0) {
    Write-Error "no PNGs produced in $FrameDir"; exit 2
}
Write-Host ">>> $($Pngs.Count) frames in $FrameDir"

# Determine PNG filename pattern. UE writes names like "VenueSeq.0000.png" or
# "0000.png"; discover the common prefix by inspecting the first file.
$First = $Pngs[0].Name
if ($First -match "^(?<prefix>.*?)(?<num>\d+)\.png$") {
    $Prefix = $Matches['prefix']
    $Digits = $Matches['num'].Length
} else {
    Write-Error "cannot parse PNG name $First"; exit 3
}
$Pattern = Join-Path $FrameDir ($Prefix + ("%0{0}d" -f $Digits) + ".png")

& $FFmpeg -y -framerate $Fps -i $Pattern -c:v libx264 -pix_fmt yuv420p -crf 18 -preset veryfast $OutMp4
if ($LASTEXITCODE -ne 0) { Write-Error "ffmpeg failed"; exit $LASTEXITCODE }

Write-Host ">>> wrote $OutMp4"
