# XSave 1.1.1 验证记录

日期：2026-12-14（Asia/Shanghai）。包名 app.xsave，versionCode 3，minSdk 29，targetSdk 35。

- :app:testDebugUnitTest / :app:lintDebug / :app:assembleRelease 成功。12 项 JVM 测试通过；Lint 0 错误，11 项非阻断警告。
- tests/test_fx_fallback.py：6 项离线测试通过，覆盖多个视频、最高画质含 HLS、来源 URL 校验、错误推文/缺少格式、元数据重载。
- tests/verify_quality.py：4 个格式选择场景通过（组合 MP4、4K+音轨、帧率、无声视频）。
- API 28 x86_64 独立测试程序 app.xsave.featurecheck：FeatureTest 9/9 通过，验证迁移、135 条历史及分页、筛选、恢复、元数据、封面、历史界面、备用开关默认关闭和持久化、Android Python 插件加载、全部条目转换。
- 同一模拟器 NetworkTest 1/1 通过：实际 Android Python 引擎从 FxTwitter 解析报告失败推文，使用生产 VideoMetadata.downloadInfo 与 DownloadPolicy 下载；完成文件记录、480 × 854 分辨率、音轨、本地封面均通过检查。联网测试使用既有本机代理，未使用 X 账号/Cookie。
- 电脑端实际下载同一推文：2,198,804 字节，ffprobe 确认 H.264 480 × 854、30.033 秒，AAC 音轨约 30.023 秒。
- 本次备用接口返回 MP4 320 × 568 / 480 × 854 及 HLS 变体；按 res,fps,br 选择 480 × 854 MP4。另一条授权公开样例 匿名解析、元数据重载及选择保持 http-10368 / 1080 × 1350。
- 新旧 ARM64 APK 的签名证书 SHA-256 一致：38019b3f4232f57dc0d0856f42f30ffdfd22b664bd4927e9e8b05831bed008c7。三个 ABI APK 均通过 apksigner verify 和 zipalign 检查。

## 范围限制

API 28 测试程序使用独立包名；正式 APK 仍为 Android 10+。本次没有在 Android 10+ 设备复测正式前台下载服务、系统分享入口及 MediaStore 相册发布的完整链路，也没有模拟系统杀进程和后台限制。第三方备用服务未来可能不可用或缺少格式；最高画质以实际可访问的格式为准。

测试期间曾用 --list-extractors 检查插件，发现该命令不加载插件，已改为真正加载插件的离线模拟下载，并通过 Android 实际联网下载复核。

公开仓库的联网测试改为显式传入推文编号，未提交个人测试链接、下载样例或签名凭据。上传 APK 与已验证的 1.1.1 交付包逐字节一致。
`n公开源码整理后再次通过 12 项 JVM 单元测试、Lint（0 错误）、6 项解析器离线测试及 instrumentation 测试源码编译。实际发布 APK 沿用此前已验证的同签名文件。
