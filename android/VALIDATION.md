# XSave Android 1.5.1 验证记录

日期：2026-12-15（Asia/Shanghai）。

本轮只增加链接输入框右上角的“清除”按钮。点击后清空输入文字并回到输入框；Android 同时清空页面草稿，避免返回首页后恢复旧文字。

- Windows 46 项现有回归测试通过。
- Windows Qt 交互检查：粘贴包含标题、表情和链接的分享文字，点击清除后输入为空且获得焦点；重复清除正常，再次粘贴正常，剪贴板内容保持不变。
- Android 31 项 JVM 测试通过，lint 0 errors / 13 warnings；正式安装包和隔离功能检查模块均编译通过。
- 三个 ABI 的 APK 均验证包名 app.xsave、版本 1.5.1 / versionCode 11，签名与已发布版本一致，可覆盖安装保留历史。
- 本轮未连接安卓设备，按钮交互未做真机验证。

本轮未重复联网媒体下载。图片、视频与后台功能的已有验证见[上一版本记录](https://github.com/mwmnvnmwm/XSave/blob/android-v1.5.0/android/VALIDATION.md)。
