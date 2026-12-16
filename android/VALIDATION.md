# XSave Android 1.7.0 验证记录

日期：2026-12-16（Asia/Shanghai）。

新增软件更新：启动时每天最多检查一次本项目 GitHub 正式发行版，可关闭/手动检查；按手机 ABI 选 APK，通过 DownloadManager 下载，校验 SHA-256、包名、递增 versionCode、versionName 和当前安装签名后，使用受限的只读 content URI 打开系统安装器。系统权限和安装确认仍由用户操作。

- 33 项 Android JVM 单元测试通过（含数字版本比较与无效版本拒绝）；lint 通过，0 errors / 16 warnings。
- 正式版三种 ABI、隔离功能测试 APK 和设备测试 APK 均成功构建。包名 app.xsave、版本 1.7.0 / versionCode 13。
- 三个 APK 均通过 apksigner 校验，沿用原证书 SHA-256：38019b3f4232f57dc0d0856f42f30ffdfd22b664bd4927e9e8b05831bed008c7。
- 新增设备测试覆盖 Android/Windows 发行区分、预发布过滤、ABI、缺失摘要/错误 URL 拒绝，以及 APK provider 其他路径和写访问拒绝。本轮仅编译，未在设备执行。
- 70 项 Windows 回归测试和 20 项共用解析器 Python 测试通过。没有修改媒体解析与下载流程、数据库版本和历史内容。

ADB 当前未连接安卓设备。本轮未真机验证系统下载通知、未知来源授权、安装确认与覆盖升级后的界面恢复；以上构建和签名检查不等同于真机更新验收。本轮没有重复媒体联网下载。此前验证见 [1.6.0 验证记录](https://github.com/mwmnvnmwm/XSave/blob/android-v1.6.0/android/VALIDATION.md)。
