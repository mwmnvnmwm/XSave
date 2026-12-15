# XSave Android 1.5.0 验证记录

日期：2026-12-15（Asia/Shanghai）。

## 本轮验证

- 用户报错样例：官方匿名页面返回 sensitiveMedia 可见性提示，Syndication 返回 TweetTombstone，FxTwitter 返回 404；不将其解释为推文已删除。
- 新增 VxTwitter 插件，实际用 Android 内置 yt-dlp 2026.12.06 在宿主 Python 上调用，以及 Windows 内置 yt-dlp 2026.12.12 调用，均解析出 1 个 1280 × 718 MP4 格式，元数据时长 34.412 秒。
- 官方 CDN 媒体 HEAD 返回 HTTP 200、video/mp4、Content-Length 4,582,633。未播放或完整下载该样例，不能把响应头验证当作完整下载测试。
- 应用解析任务按顺序经过官方 / Syndication / FxTwitter 后转入 VxTwitter，并进入 choosing。选项显示“VxTwitter 单一格式”；确认前未下载媒体。
- 7 项 VxTwitter 插件测试、6 项原 FxTwitter 插件测试通过。新增覆盖返回推文 ID 校验、多视频不丢失、外域/异常端口/用户信息拒绝、单格式标注、URL 分辨率优先、Android/Windows 插件一致。
- 46 项 Windows 测试通过：包括独立默认关闭开关、关闭 FxTwitter 时仍可单独开启 VxTwitter、前序成功不调用备用服务、YouTube/小红书不调用第三方 X 解析、画质标注与现有任务逻辑。

## 小红书图片验证

- 用户提供的图文样例在 Android 内置引擎（宿主 Python）与 Windows 引擎均解析出 9 张图片，保持帖子顺序，不把视频封面误判成图集。
- Windows 应用代码和最终 PyInstaller EXE 均在隔离资料目录中完整下载 9 张图片，顺序命名为 001.jpg 至 009.jpg，全部可解码，实际尺寸均为 1080 × 1440；未生成 ZIP，下载历史记录完整。
- Android 正式 ImageTransfer Java 类在宿主 JVM 上联网下载相同 9 张图片，与 Windows 结果逐张 SHA-256 一致。这是宿主测试，不是 Android 设备测试。
- 7 项图集解析测试通过，覆盖详情图片地址、顺序、稳定标识、缺图报错、视频封面区分、视频委托与两端插件一致；5 项图片传输/任务回归覆盖格式校验、错误内容拒绝、取消清理、暂停继续跳过成品和删除保留成品。
- Windows 共 46 项回归测试通过；FxTwitter 6 项、VxTwitter 7 项、图集 7 项插件测试通过。历史界面的图片数量、“查看图片”和帖子文件夹入口已通过自动化测试。
- 旧小红书视频样例仍返回 3 个视频格式，继续走画质选择流程。未重复完整下载 X / YouTube 视频。
- 图片来自页面提供的详情地址，不重新压缩；页面元数据的原始尺寸与实际详情图片尺寸不同，不宣称获得原图。Live 图仅保存静态图片。

## 使用边界

VxTwitter 为独立可选的第三方服务，升级不会自动启用。开启后发送推文编号和请求 IP，不读取账号、Cookie 或本地历史；媒体只接受 X 官方 CDN 的 HTTPS 地址。通常只提供一个 MP4 格式，不能保证平台所有清晰度或绝对最高画质。平台/第三方接口变化仍可能导致失败。

本轮未执行 Android 实机安装、相册发布、图片查看或后台下载测试，ADB 无设备；不能以宿主 Java 下载测试代替设备验证。测试代码不含实际用户帖子、媒体地址或账号数据。

Android：31 项 JVM 测试通过；lint 0 errors / 13 warnings（新增一个与现有开关一致的 SwitchCompat 建议）。正式 APK 要求 Android 10+，包名 app.xsave，versionCode 10，沿用原签名，可覆盖安装保留历史。隔离功能测试新增 VxTwitter 开关与插件安装检查，只编译验证、不计作设备测试通过。

三个 ABI 的正式 APK 已验证包名 app.xsave、versionName 1.5.0、versionCode 10；签名证书与上一版本一致，APK 内的 Fx / Vx / 小红书插件与源码逐字节一致。
