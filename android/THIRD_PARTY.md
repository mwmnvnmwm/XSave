# 开源组件

- **youtubedl-android 0.18.1**：GPL-3.0，Android 执行封装及 Python 运行环境。
  源码：https://github.com/yausername/youtubedl-android/tree/0.18.1
  Maven：https://central.sonatype.com/artifact/io.github.junkfood02.youtubedl-android/library/0.18.1
- **yt-dlp 2026.12.06**：Unlicense，发行二进制还可能包含其他许可证组件，见官方说明。
  源码及发行：https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.06
  内置资源 `app/src/main/res/raw/ytdlp` 来自官方发行，按官方 SHA-256 校验。
- **FFmpeg**：通过同版本 youtubedl-android:ffmpeg 发行，具体配置与许可证见该项目 BUILD_FFMPEG.md 及构建脚本。
  https://github.com/yausername/youtubedl-android/blob/0.18.1/BUILD_FFMPEG.md
  上游源码：https://ffmpeg.org/download.html
- **AndroidX / Kotlin / Jackson**：Apache-2.0；**Commons IO**：Apache-2.0。
  传递依赖版本可运行 `gradlew :app:dependencies` 检查。

没有修改上述库的源码。下载引擎资源替换为官方 2026.12.06 发行。
新增的 `xsave_fx.py` 是 XSave 自有解析插件，遵循本项目 GPL-3.0 许可证；没有复制 FxEmbed 服务端实现。
可选外部服务：FxTwitter / FxEmbed 公共 API，文档 https://docs.fxembed.com/ ，服务源码 https://github.com/FxEmbed/FxEmbed 。该服务不随 APK 分发，也不由 XSave 控制；默认关闭，开启时在界面披露数据传输范围。
发布衍生 APK 时，应同时提供相应源码、许可证与依赖构建信息，并遵守各组件的许可要求。


VxTwitter 为独立选择的外部公共 API，默认关闭；文档与服务源码：https://github.com/dylanpdx/BetterTwitFix/blob/main/api.md 。服务端不随应用分发。本应用解析插件按公开响应结构自行实现，不读取账号或 Cookie。
