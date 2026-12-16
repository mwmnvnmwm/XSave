# 开源组件与对应源码

应用源代码、打包脚本、Windows 图标及 `xsave_fx.py` 以 GPL-3.0 发布。备用插件沿用已验证的 XSave Android 插件，没有复制 FxEmbed 服务端源码。

| 组件 | 版本 | 许可证 / 源码 |
| --- | --- | --- |
| Python | 3.12.16 | PSF；[CPython 源码](https://github.com/python/cpython/tree/v3.12.16) |
| PySide6 Essentials / Shiboken6 | 6.12.1 | LGPL-3.0 / GPL；[对应源码](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=v6.12.1) |
| Qt | 6.12.1 | LGPL-3.0 / GPL，部分工具有 Qt GPL exception；[源码及子模块](https://code.qt.io/cgit/qt/qt5.git/tree/?h=v6.12.1) |
| yt-dlp Windows 官方 EXE | 2026.12.12 | 项目 Unlicense，编译发行包含额外组件许可；[发行包](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.12)、[对应源码](https://github.com/yt-dlp/yt-dlp/tree/2026.12.12)、[发行说明](https://github.com/yt-dlp/yt-dlp#license) |
| FFmpeg / FFprobe Gyan essentials | 9.1 | GPL-3.0；[构建提供方](https://www.gyan.dev/ffmpeg/builds/)、[对应 FFmpeg 源码](https://github.com/FFmpeg/FFmpeg/commit/74e4393595) |
| Deno | 2.9.9 | MIT；[源码与依赖清单](https://github.com/denoland/deno/tree/v2.9.9)、[发行包](https://github.com/denoland/deno/releases/tag/v2.9.9) |
| PyInstaller | 6.22.3 | GPL-2.0-or-later，含打包发行例外；[源码](https://github.com/pyinstaller/pyinstaller/tree/v6.22.3) |

Qt DLL、Python DLL、插件和下载工具以独立文件分发，未修改上述组件源码。原始许可全文随 `licenses/` 提供，FFmpeg 的确切配置、外部依赖及来源说明保留在 `vendor/FFmpeg-README.txt`（发行包内为 `_internal/vendor/FFmpeg-README.txt`）。重建 FFmpeg 时应使用该配置及相应依赖；依赖组件源码来源见提供方构建文档。

PyInstaller 的许可证例外允许独立作品按自己的许可分发。构建时使用 PyInstaller hooks，源码构建依赖见 requirements-build.txt。

FxTwitter 是可选外部 API，不随程序分发，也不由 XSave 控制。[接口说明](https://docs.fxembed.com/)，[服务源码](https://github.com/FxEmbed/FxEmbed)。启用时的数据传输已在设置界面披露。

Qt 6.12 的 Windows 系统要求参见[官方支持平台](https://doc.qt.io/qt-6/supported-platforms.html)。本次在 Windows 10 22H2（19045）主机验证，未在独立 Windows 11 机器上运行。

Windows 短链接预解析使用 Requests 2.34.2（Apache-2.0，https://github.com/psf/requests）、PySocks 1.7.1（BSD，https://github.com/Anorov/PySocks）、urllib3 2.8.0（MIT，https://github.com/urllib3/urllib3）、charset-normalizer 3.5.3（MIT，https://github.com/jawah/charset_normalizer）、idna 3.22（BSD，https://github.com/kjd/idna）和 certifi 2026.11.20（MPL-2.0，https://github.com/certifi/python-certifi）。原始许可证随 licenses/ 分发。

VxTwitter 为独立选择的外部公共 API，默认关闭；文档与服务源码：https://github.com/dylanpdx/BetterTwitFix/blob/main/api.md 。服务端不随应用分发。本应用解析插件按公开响应结构自行实现，不读取账号或 Cookie。

Windows 图片下载在 TLS EOF 后可调用系统自带的 `System32/curl.exe`，未在发行包中另外分发 curl。保持 HTTPS 证书校验与应用所选代理；[curl 证书验证说明](https://curl.se/docs/sslcerts.html)。
