# XSave · Android 与 Windows 视频与图片下载

从 X / Twitter 推文、YouTube（含 Shorts）和小红书视频帖子保存可用的最高画质视频，支持小红书图文图片批量保存、封面和本地下载历史。

[所有发行版本](https://github.com/mwmnvnmwm/XSave/releases) · [反馈问题](https://github.com/mwmnvnmwm/XSave/issues) · [参与开发](CONTRIBUTING.md)

| 平台 | 当前版本 | 下载 | 源码与使用说明 |
| --- | --- | --- | --- |
| Android 10+ | 1.7.0 | [主流手机 ARM64 APK](https://github.com/mwmnvnmwm/XSave/releases/download/android-v1.7.0/XSave-1.7.0-arm64-v8a.apk) · [其他架构及校验文件](https://github.com/mwmnvnmwm/XSave/releases/tag/android-v1.7.0) | [android/](android/README.md) |
| Windows 10 1809+ / 11 x64 | 1.6.0 | [免安装 ZIP](https://github.com/mwmnvnmwm/XSave/releases/download/v1.6.0/XSave-Windows-1.6.0-x64.zip) | 本页下方；桌面源码位于仓库根目录 |

Android 使用方式：在 X 或 YouTube 中点“分享” → XSave，或将小红书帖子的整段“复制链接”文字粘贴进应用，先解析链接，确认后下载到相册 `Movies/XSave`。已有官方版本直接覆盖安装以保留历史；不要先卸载。备用解析默认关闭，可在应用首页启用。

Android 支持后台下载：开始后可切换应用或锁屏，通知栏显示进度并支持暂停、继续；首页提供通知和电池设置入口。系统中断时保留所选画质和缓存，重新打开后可继续。部分手机需要允许后台运行，详见 [后台下载说明](android/README.md#131-后台下载)。

## 软件自动更新

从 Windows 1.6.0 / Android 1.7.0 起，启动时每天最多检查一次本项目 GitHub 正式发行版，有新版会提示下载。可关闭自动检查，也可随时手动检查。旧版首次需要手动安装本版一次；以后不必到网页下载安装包。

- Windows：设置 → 软件更新 → 下载更新 → 安装已下载的更新。先暂停或完成下载任务，程序自动关闭、替换文件并重新打开，保留历史及媒体。使用当前代理设置，校验 GitHub 提供的 SHA-256；替换失败时尝试恢复旧版。程序文件夹须可写。暂存包位于应用数据目录的 updates，旧版程序备份位于程序文件夹旁的 XSave.backup-*；确认新版正常后可在退出应用时自行删除这些备份和暂存文件。
- Android：首页 → 软件更新。自动选择手机架构，通过系统下载服务下载，校验 SHA-256、包名、版本和原签名后打开系统安装界面。首次需允许 XSave“安装未知应用”，每次安装仍需系统确认；覆盖安装保留历史，不要先卸载。下载过程中可切换应用，返回 XSave 后继续校验安装。
- 更新检查会连接 api.github.com；下载连接 GitHub 发行文件服务，只发送获取公开发行信息/文件所需请求，不上传帖子链接、账号或本地历史。关闭自动检查后仍可手动更新。“更新解析引擎”是安卓原有独立功能，不等同于软件更新。

## Windows 版

普通使用者请从 Releases 下载 `XSave-Windows-1.6.0-x64.zip`；GitHub 自动生成的 Source code 压缩包是源码，不是可运行程序。

![XSave 桌面界面](docs/desktop.png)

![画质选择界面（示例数据）](docs/quality.png)

## 使用

下载历史支持组合筛选：平台（全部平台、X / Twitter、YouTube、小红书）、类型（全部类型、视频、图片）、状态与关键词。切换条件后重新计算记录数和分页；已有历史自动参与分类。

链接输入框右上角新增“清除”按钮，一键清空上次粘贴的分享文字，并回到输入框，方便粘贴下一条链接。

1. 解压整个发行 ZIP 到一个固定文件夹，再双击 `XSave.exe`。不要直接在压缩包内运行，也不要单独移动 EXE；`_internal` 内含运行库和下载工具。
2. 从 X、YouTube 或小红书复制帖子链接，点“粘贴链接” → “解析链接”；视频选择画质后点“下载所选画质”，小红书图文自动逐张保存。也支持含链接的分享文字、拖入链接及 Ctrl+Enter。
3. 默认保存到当前用户的 `Videos\XSave`。可在“设置”里修改目录和代理。
4. 部分推文的匿名接口不返回视频时，在“设置”勾选“X 解析失败时使用 FxTwitter”，点“保存设置”，再重试失败任务。

下载过程中关闭窗口会继续留在系统托盘；双击托盘图标重新打开，在托盘菜单点“退出”可停止任务。退出后的未完成任务需要手动继续或重试。暂停保留缓存，继续时尝试断点续传；服务器不支持续传或链接失效时可能需要重新下载。删除任务会删除记录、封面和未完成缓存，已保存的图片和视频保留。没有活动任务时关闭窗口即退出。

## 小红书视频与图片

在小红书视频帖子中选择“复制链接”，把标题、表情和链接组成的整段文字粘贴到 XSave，点“解析链接”。支持 `xiaohongshu.com/explore/…`、`/discovery/item/…` 与常见 `xhslink.com` 分享短链接，也能处理 Markdown 中的反斜杠转义。

应用保留访问帖子需要的 `xsec_token`、`xsec_source`，移除其他分享跟踪参数；不需要手动提取链接。小红书直接使用平台页面与媒体 CDN，不会使用 FxTwitter 或 VxTwitter，不读取浏览器登录凭据。封面、画质选择、暂停继续和下载历史沿用现有流程。

可用清晰度取决于平台实际返回的格式；同一画质可能有多个 CDN 线路，列表会标注线路编号。本轮样例匿名访问只返回 720p，不代表所有视频都能获得 1080p/4K。链接失效或平台要求验证时，请重新从帖子复制完整链接后重试；不支持私密内容、需要登录才能访问的内容及直播。

## 小红书图片批量保存

复制图文帖的完整分享文字，在首页粘贴后点“解析链接”。应用识别图片后立即按帖子顺序逐张下载，不需要选择视频画质，不生成 ZIP。

- Android：写入相册 `Pictures/XSave`，文件名包含帖子编号和图片序号。
- Windows：写入已设置保存目录内的 `XiaoHongShu_帖子编号` 子文件夹，按 `001.jpg`、`002.jpg` 等编号；扩展名按实际图片格式确定。
- 下载历史显示图片数量，支持查看图片、暂停、继续及删除记录。继续时跳过本任务已保存的图片；未完成的单张图片重新下载。删除任务保留已保存的图片。
- 保存平台页面提供的详情图片，不重新压缩，不承诺原始分辨率；Live 图只保存静态图片。普通视频的封面不会当成图集。

## 功能

- 视频下载前必须确认画质：列出分辨率、帧率、编码、容器、码率和可获取的估算大小；音频流会自动合并，不把音频单独列成视频画质。
- 多视频逐个选择；“稍后选择”保留任务，重启后可继续。确认时重新解析，所选格式消失则要求重选，不会静默换成其他画质。

- YouTube 单视频与 Shorts 下载；分享链接包含播放列表时仅下载当前视频。Windows 内置 Deno，Android 内置 QuickJS，无需另外安装运行组件。
- YouTube 高清视频通常需要合并分离的音视频流，自动使用 FFmpeg 无损合并；按源编码保存为 MP4 或 MKV，播放器需要支持对应编码。

- 列出当前接口返回的全部可下载视频格式，按分辨率、帧率、码率排序，默认选中最高画质，不重新压缩；同时考虑 MP4 与 HLS，保留可用音轨，同一推文的多个视频全部处理。
- 下载队列、进度、暂停、继续、删除、取消、失败重试、可复制的错误详情。
- 解析后显示封面；封面网络请求失败时，完成下载后尝试本地截帧。
- 本地 SQLite 历史，标题 / 作者 / 视频编号搜索，状态筛选，分页加载，播放视频与打开文件夹。
- 完整文件先写入保存目录内的临时文件，再发布；不会覆盖不同内容的同名文件。部分任务失败时保留已完成视频。
- 系统代理、直连和手动代理。系统代理模式读取静态代理；PAC 用户请手动填写本地代理端口。
- 单实例运行；程序与历史数据分离，更新时更换程序目录即可保留历史。

## 隐私与范围

默认连接对应的 X / YouTube / 小红书 平台与媒体 CDN。YouTube 和小红书不会使用第三方 X 解析。FxTwitter 与 VxTwitter 为两个独立开关，默认关闭；开启后，在前面的可用 X 接口均失败时，分别连接 `api.fxtwitter.com` / `api.vxtwitter.com`，发送推文编号，对方可见请求 IP。不发送账号、Cookie 或本地历史。视频与封面仍从 X CDN 下载。关闭后不再发起新的备用请求，已发出的请求不能撤回。

无广告、统计或自建服务器，不读取浏览器登录凭据。设置、封面和历史存放在 `%LOCALAPPDATA%\XSaveDesktop`；取消/失败任务的临时文件也保留在此，以便重试。请仅下载你有权保存的内容。

最高画质指当前接口返回且可访问的格式，不保证第三方始终可用或提供全部格式。不支持直播、私密推文和付费内容。接受原推文或 YouTube 视频链接（watch、youtu.be、shorts、embed、live 回放），移除跟踪和播放列表参数；视频 CDN 直链不能用于完整画质选择。没有内置代理服务，电脑网络须能访问所需站点。

## 构建

以下为 Windows 构建步骤；Android 的 JDK、Gradle、SDK 和签名配置见 [Android 构建说明](android/README.md#构建)。

Python 3.12 x64，依赖版本见 `requirements-build.txt`。PyInstaller onedir 分发，Qt 动态库保持独立，用户可替换兼容运行库。无需管理员权限。

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.venv\Scripts\python.exe tools\fetch_vendor.py
.venv\Scripts\python.exe -m PyInstaller --noconfirm XSave.spec
```

网络受限时，下载依赖时可通过 pip 的 `--proxy` 和 fetch_vendor.py 的 `--proxy` 指定本机代理。获取脚本核验固定 SHA-256，校验失败不会安装。

```powershell
.venv\Scripts\python.exe tests\test_core.py
.venv\Scripts\python.exe tests\test_ui.py
.venv\Scripts\python.exe tests\live_download.py --root .test-live --url "https://x.com/USERNAME/status/TWEET_ID" --fallback
```

联网测试仅下载你显式指定的视频到隔离目录，不接触正式历史；`--fallback` 会启用第三方备用解析，可按需传入 `--proxy`。发行包验证结果见 [VALIDATION.md](VALIDATION.md)。当前构建未做 Authenticode 代码签名；可按随包 SHA256SUMS.txt 核验交付文件。

应用代码：GPL-3.0；第三方组件版本、许可证及对应源码位置见 `THIRD_PARTY.md` 和 `licenses/`。

### 小红书短链接修复（2026-12-15）

先展开官方分享短链接，在跳到登录页之前提取原帖地址；保留访问需要的分享参数。兼容官方登录跳转中的原帖地址，不需要登录账号。限制跳转次数、网络超时和目标域名；暂停或删除后丢弃迟到的解析结果。旧版失败任务可在更新后直接重试。

### X 备用解析改进（Android 1.6.0 / Windows 1.5.1）

某些可正常播放的推文，在匿名接口中返回可见性提示，FxTwitter 也可能返回 404；这不证明推文已删除。新增独立的“备用解析（VxTwitter）”开关，默认关闭。安卓在首页开启，Windows 在设置中开启并保存，再重试原任务。FxTwitter 可以保持关闭，也能使用 VxTwitter。

VxTwitter 通常只提供一个 MP4 地址，画质选项标注“VxTwitter 单一格式”，不会宣称列出了平台所有画质或保证绝对最高画质。仍需确认画质后才下载，不导入账号或 Cookie；不保证第三方服务对所有推文有效。

### Windows 1.5.1 图片连接重试

图片下载遇到 TLS EOF、连接中断、超时或不完整传输时，最多尝试 3 次，每次重新建立连接。发生 TLS EOF 时，若 Windows 自带的 curl 可用，后续尝试改用系统 HTTPS 下载组件，并保持同一代理线路。任务显示重试进度，等待期间仍可暂停/取消；已保存的图片不重复下载。保持原有代理设置及 HTTPS 证书校验，证书错误不自动重试。如果持续失败，请检查系统代理；可在设置中手动切换为“直接连接”后重试原任务。
