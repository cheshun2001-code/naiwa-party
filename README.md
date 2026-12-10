# 奶蛙派对

Windows 桌宠控制台。开场一只大奶蛙先盯看、眨眼，然后直接切为两只、四只、两只，最后铺满桌面。奶蛙沿同一时间线继续动作，大笑原声只播放一次。笑完后，各格按所选方向切换动作。

## Windows 下载

从 [GitHub Releases](https://github.com/cheshun2001-code/naiwa-party/releases/latest)
下载 `NaiwaParty-Windows-x64.zip`，完整解压后双击 `NaiwaParty.exe`。
发布包自带运行时、35 种动作和大笑原声，无需另外安装 Python 或下载素材。

## 从源码运行

使用 Windows 和 Python 3.11 或更新版本。在项目目录运行：

```powershell
python -m pip install -r requirements.txt
```

从 [原版大笑奶蛙发布页](https://github.com/tzshuai07/naiwa/releases/tag/v1.0.0) 取得素材包并解压。把环境变量指向含 `frames/`（完整 438 张 PNG）和 `naiwa.wav` 的目录：

```powershell
$env:NAIWA_MEDIA_DIR = 'C:\你的路径\naiwa-pet'
python .\奶蛙派对.pyw
```

若已将同一素材包放在 `%LOCALAPPDATA%\DesktopPets\Naiwa\naiwa-pet`，无需设置环境变量。程序只读取图片和音频，无需运行素材包内的 EXE。

- 在「派对控制」中静音播放预览，或按当前设置一键启动桌面效果。
- 在「手动选角」中点卡片单独添加角色，双击桌宠可以大笑。
- 直接开场可运行 `python .\奶蛙派对.pyw --laugh`。

## 可选动作素材

Git 仓库保存源码，完整素材随 Windows 发布包提供。从源码运行时，可以用本地导入脚本补充动作：

```powershell
python .\import_gallery.py --studio 'C:\源码\HanYang-naiwa' --desktop 'C:\源码\ChanglinY-naiwa' --classic 'C:\源码\yellow-belly-creature-desktop'
```

三个参数可以任选。脚本读取对应仓库在本机的副本并生成本地动作目录。

| 动作组 | 上游 |
|---|---|
| 搞怪剧场 | [HanYang544/naiwa](https://github.com/HanYang544/naiwa) |
| 桌面日常 | [ChanglinY/naiwa](https://github.com/ChanglinY/naiwa) |
| 经典动作 | [woainiunai/yellow-belly-creature-desktop](https://github.com/woainiunai/yellow-belly-creature-desktop) |

本仓库的程序源码采用 [MIT 许可证](LICENSE)。第三方素材及运行时来源见 [第三方说明](THIRD_PARTY.md)。
