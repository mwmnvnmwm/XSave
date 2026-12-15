# XSave Android 1.6.0 验证记录

日期：2026-12-15（Asia/Shanghai）。

下载历史新增平台（全部平台、X / Twitter、YouTube、小红书）和类型（全部类型、视频、图片）选择，与搜索、状态筛选同时生效。切换条件会重置分页；列表与总数使用同一查询条件。

- Windows 49 项回归测试通过。新增验证跨平台/类型/状态/关键词组合、分页和总数、域名边界、旧视频历史、重新打开数据库、切换筛选及往返历史页面。
- 平台根据原始帖子链接分类，FxTwitter / VxTwitter 解析的记录仍属于 X；小红书长短链接均可分类。Windows 沿用已有 media_type 列。
- Android 31 项 JVM 测试及 lint 通过（0 errors / 13 warnings），正式 APK 与隔离功能测试模块编译通过。
- 将实际编译的 Android 查询方法在宿主 JVM 调用，生成 SQL 并在宿主 SQLite 上执行：36 种平台/类型/状态组合、总数、分页限制和含 % / _ 的字面搜索通过。此检查不等同于 Android 设备测试。
- Android 数据库版本从 1 升级到 2，事务内添加 media_type 查询列并从旧 JSON 回填图片类型，保留原始记录、图片 URI 和文件名；早期视频记录默认归为视频。已新增迁移与组合查询的设备测试代码，本轮仅编译，未在设备运行。
- 三个 ABI 均验证版本 1.6.0 / versionCode 12、包名 app.xsave，签名与旧版本相同。ADB 未连接设备，筛选界面、旋转恢复和历史迁移未做真机验证。

本轮未重复联网媒体下载；此前功能验证见[上一版本记录](https://github.com/mwmnvnmwm/XSave/blob/android-v1.5.1/android/VALIDATION.md)。
