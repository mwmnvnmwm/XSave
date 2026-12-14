# XSave Android 1.2.0 验证记录

测试日期：2026-12-14（Asia/Shanghai）。正式应用要求 Android 10+。

## 已通过

- 14 项 JVM 单元测试、Android lint、三个架构的 release 构建。
- 10 项隔离功能测试：分享 YouTube 链接及消费状态、YouTube 封面地址验证、历史迁移与搜索分页、封面截帧、X 备用开关与插件等。
- 6 项 Python 备用解析回归测试，以及真实 yt-dlp 格式选择器的 4 组最高质量场景。
- API 28 x86_64 隔离测试应用使用实际 Android Python、QuickJS、yt-dlp、FFmpeg，完整下载公开 YouTube 短视频。选择格式 230+140，输出 320 × 240，检查音轨、完成文件记录和本地封面均通过。这包含分离视频与音轨的合并。
- 用户提供的长视频可由 Android 原生引擎解析，返回 4K 格式。Windows 对同一长视频下载前 12 秒，确认 3840 × 2160 / 60 fps 且含音轨。
- 三个 APK 的签名证书 SHA-256 均与旧版本相同：`38019b3f4232f57dc0d0856f42f30ffdfd22b664bd4927e9e8b05831bed008c7`。包名 app.xsave，versionName 1.2.0，versionCode 4。

## 未通过或未覆盖

- Android 的长视频 12 秒截取测试遇到 FFmpeg 经测试 HTTP 代理连接 HLS 的 I/O 错误，未算作通过。正式应用的完整下载策略不包含截取参数；上述完整短视频下载与合并通过。
- 本轮未在 Android 10+ 实机完整运行前台服务与 MediaStore 相册发布。API 28 隔离测试不能替代这些检查；旧版本曾由用户实机测试，本版仍需实际手机覆盖安装验证。
- 未完整下载约 24 分钟的 4K 长视频；未测试付费、需要登录、地域受限视频，不保证此类内容可用。

内置引擎 yt-dlp 2026.12.06（含 EJS），youtubedl-android / FFmpeg 包版本 0.18.1。备用解析仅用于 X，YouTube 不连接 FxTwitter。覆盖安装保留历史与封面，请不要先卸载。
