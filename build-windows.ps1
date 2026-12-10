param(
    [string]$MediaPath = "$env:LOCALAPPDATA\DesktopPets\Naiwa\naiwa-pet"
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$media = (Resolve-Path -LiteralPath $MediaPath).Path
$gallery = Join-Path $root 'naiwa-gallery-assets'
$work = Join-Path $root 'build'
$out = Join-Path $root 'dist'
$frames = Join-Path $media 'frames'
$audio = Join-Path $media 'naiwa.wav'
$icon = Join-Path $media 'naiwa.ico'
if (@(Get-ChildItem -LiteralPath $frames -Filter '*.png').Count -ne 438) {
    throw '发布需要 438 张大笑动画帧。'
}
$data = @('--add-data', ($frames + ':naiwa-media/frames'), '--add-data', ($audio + ':naiwa-media'))
foreach ($name in 'studio','desktop','classic') {
    $path = Join-Path $gallery $name
    if (!(Test-Path -LiteralPath $path -PathType Container)) {
        throw "缺少素材目录：$name"
    }
    $data += '--add-data', ($path + ":naiwa-gallery-assets/$name")
}
New-Item -ItemType Directory -Force -Path $work | Out-Null
python -m PyInstaller --noconfirm --windowed --name NaiwaParty --icon $icon --distpath $out --workpath (Join-Path $work 'pyinstaller') --specpath $work @data (Join-Path $root '奶蛙派对.pyw')
if ($LASTEXITCODE -ne 0) { throw 'Windows 打包失败。' }
$folder = Join-Path $out 'NaiwaParty'
Copy-Item -LiteralPath (Join-Path $root 'LICENSE'), (Join-Path $root 'THIRD_PARTY.md') -Destination $folder
@'
import importlib.metadata
import shutil
import sys
import urllib.request
from pathlib import Path

target = Path(sys.argv[1]) / "runtime-notices"
target.mkdir(exist_ok=True)
for name in ("PySide6", "PySide6_Essentials", "shiboken6", "PyInstaller"):
    try:
        dist = importlib.metadata.distribution(name)
    except importlib.metadata.PackageNotFoundError:
        continue
    folder = target / name
    folder.mkdir(parents=True, exist_ok=True)
    for entry in dist.files or ():
        if any(word in entry.name.lower() for word in ("license", "copying", "notice")):
            source = dist.locate_file(entry)
            if source.is_file():
                shutil.copy2(source, folder / entry.name)
for folder in (Path(sys.base_prefix), Path(sys.executable).parent):
    source = folder / "LICENSE.txt"
    if source.is_file():
        shutil.copy2(source, target / "Python-LICENSE.txt")
        break
for license_name in ("LGPL-3.0-only.txt", "GPL-3.0-only.txt"):
    url = f"https://raw.githubusercontent.com/qt/qtbase/dev/LICENSES/{license_name}"
    with urllib.request.urlopen(url, timeout=20) as source:
        (target / license_name).write_bytes(source.read())
'@ | python - $folder
if ($LASTEXITCODE -ne 0) { throw '收集运行时许可证失败。' }
@'
奶蛙派对 · Windows 便携版

1. 解压整个 ZIP，保留 NaiwaParty.exe 和 _internal 文件夹。
2. 双击 NaiwaParty.exe，点「一键启动」或进入「手动选角」。
3. 要收起奶蛙，在控制面板点「全部收起」。

无需另外安装 Python，也无需单独下载角色或声音。
'@ | Set-Content -LiteralPath (Join-Path $folder '使用说明.txt') -Encoding utf8
$archive = Join-Path $out 'NaiwaParty-Windows-x64.zip'
tar.exe -a -cf $archive -C $out 'NaiwaParty'
if ($LASTEXITCODE -ne 0) { throw '无法生成发布 ZIP。' }
Get-Item -LiteralPath $archive | Select-Object Name, Length
