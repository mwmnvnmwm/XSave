# XSave 1.4.1 · 安卓 X / YouTube / 小红书 视频下载

[下载 Android 1.4.1](https://github.com/mwmnvnmwm/XSave/releases/tag/android-v1.4.1) · [直接下载主流手机 APK](https://github.com/mwmnvnmwm/XSave/releases/download/android-v1.4.1/XSave-1.4.1-arm64-v8a.apk)

Android 10+ 的个人视频下载应用。支持小红书视频复制链接、X 推文与 YouTube 单视频（含 Shorts）分享；解析该推文的全部视频或分享的单个 YouTube 视频，逐个选择画质并确认后下载，保存到相册的 `Movies/XSave`。

## 1.4.1 小红书视频

- 在小红书视频帖子中点“复制链接”，将整段文字（包括标题、表情、链接）粘贴到首页，再点“解析并选择画质”。同时支持应用分享入口。
- 支持 `/explore/`、`/discovery/item/` 长链接和常见 `xhslink.com` 短链接；兼容 Markdown 反斜杠转义。
- 保留帖子访问需要的 `xsec_token` 和 `xsec_source`，无需手动清理分享文字。小红书任务不会发送给 FxTwitter，不导入账号或 Cookie。
- 沿用封面、所有可用视频格式、后台下载、暂停继续、删除和历史。相同画质的不同 CDN 地址标注“线路”。小红书封面自动使用 HTTPS。
- 实际清晰度取决于平台返回结果，本轮样例匿名访问只返回 720p，不能承诺所有帖子均提供 1080p/4K。图文帖、私密/登录限制内容与直播不在支持范围；链接失效时重新从帖子复制完整分享链接。
- 版本 1.4.1 / versionCode 8，签名与包名不变，直接覆盖安装保留历史。

## 1.3.1 后台下载

- 选择画质并确认后，下载由独立的前台服务执行，可返回桌面、切换应用或锁屏。没有下载任务时停止服务并释放唤醒锁。
- 通知栏显示当前任务标题和进度，可直接暂停；暂停通知提供“继续”，无需先进入应用。后台解析完成时提示“选择画质”，确认前仍不下载视频。
- 首页新增“后台下载设置”，显示通知和电池优化状态，并提供系统设置入口。Android 13+ 请允许下载通知；拒绝通知不阻止下载，但无法使用通知栏按钮。
- 若锁屏后中断，在系统电池设置中把 XSave 设为“不限制”或“不优化”，按手机系统要求允许后台运行。此设置由用户在系统界面决定。
- 系统中断或达到后台服务时限时，将未完成任务保留为“已暂停”，保留所选画质、进度和临时文件；重新打开后点“继续”。续传取决于源站支持。
- 不自动绕过强行停止或重启。Android 15+ 对 dataSync 前台服务有后台运行时限，达到时限后会暂停并提示重新打开应用。长时间熄屏还可能触发系统省电限制，不能保证所有厂商系统永久保活。参见 [Android 前台服务时限](https://developer.android.com/develop/background-work/services/fgs/timeout) 与 [Doze 电源管理](https://developer.android.com/training/monitoring-device-state/doze-standby)。
- 版本 1.3.1 / versionCode 6，包名与签名保持不变，直接覆盖安装保留历史。

## 1.3.0 画质选择与任务管理

- 先解析、列出全部可用画质，确认后下载。显示分辨率、帧率、编码、容器、码率与估算大小，默认选中最高画质。
- 同一推文中的每个视频分别选择；音轨自动合并。列表不包含纯音频、缩略图或 DRM 格式。
- 关闭窗口或点“稍后选择”会保留待选任务，不会开始下载；重启后仍可继续。
- 确认时重新解析，所选格式消失则要求重新选择；不自动改为最高或最低画质。
- 新增暂停、继续和删除。暂停保留临时数据；继续时尝试断点续传，是否从原位置继续取决于源站。删除任务只清理记录、封面和未完成缓存，已保存的视频保留。
- 版本 1.3.0 / versionCode 5，沿用原签名。

## 1.2.0 YouTube 支持

- 同一应用支持 X 与 YouTube。支持 watch、youtu.be、Shorts、embed 和已结束的 live 回放链接；含播放列表参数的分享只下载当前视频。
- 沿用最高可用画质、音视频无损合并、封面和下载历史。高清格式可能保存为 MKV，需使用支持源编码的播放器。
- YouTube 使用内置 QuickJS 与 yt-dlp EJS，不发送到 FxTwitter；没有引入账号、Cookie 或新的第三方解析服务。
- versionCode 4，签名与旧版相同，可覆盖安装保留历史。

## 1.1.1 解析兼容修复

- 首页新增默认关闭的“备用解析（FxTwitter）”。用户开启后，两个 X 解析接口失败时，会请求 `api.fxtwitter.com/status/{推文编号}`。第三方服务可见推文编号和请求 IP；不发送 X 账号、Cookie 或本地历史记录。视频和封面仍从 X 的 CDN 下载。关闭后不再发起新的备用请求，已经发出的请求不能撤回。
- 同时读取备用服务返回的 MP4 与 HLS 格式，仍按分辨率、帧率、码率选择可用最高质量。第三方可能暂时不可用或缺少格式，不能保证所有推文均可下载。
- 修复多视频列表重新读取时丢失条目，以及旧格式选择残留的问题；下载前将完整解析结果转换为视频数组，由引擎清理旧选择后重新选画质。
- 修复将网页、包路径等普通错误误判为“需要登录”的提示；失败详情保留每次解析尝试。
- 版本号 1.1.1 / versionCode 3，沿用原包名与签名。覆盖安装保留现存历史和封面；不要先卸载。
- 已在电脑上通过新解析器完整下载一条已获授权的公开测试推文，格式为 480 × 854、H.264 + AAC、约 30 秒。此前的 1080 × 1350 样例保持可用。Android 测试范围及限制见交付目录的 VALIDATION.md。

## 1.1 新增功能

- 解析完成后异步加载视频封面和标题；封面下载失败不影响视频下载，视频完成时可从本地视频截帧补齐。
- 封面独立缓存在本机，重启或清理临时下载文件后仍能显示。旧记录会尝试从已保存的视频生成封面。
- 首页右上角“下载历史”：按时间倒序、标题/作者/推文编号搜索、完成状态筛选、每页 20 条逐步加载。
- 历史记录不再自动裁剪到 100 条；保留开始/结束时间、原推文入口和视频打开入口。
- 版本号 1.1.0 / versionCode 2，沿用 1.0 的包名和签名，直接覆盖安装即可迁移现存旧记录。
- 旧版本已经自动淘汰的记录不能凭空恢复；没有本地视频且没有封面缓存的旧记录显示占位图。

## 安装与使用

1. 将 `XSave-1.4.1-arm64-v8a.apk` 传到安卓手机并覆盖安装。系统提示时，为打开 APK 的文件管理器允许“安装未知应用”。
2. 在 X 或 YouTube 中点“分享” → “分享到其他应用” → “XSave · 视频下载”；小红书可直接复制帖子的分享文字，在首页点“粘贴”。
3. 默认开始解析，列出可用画质；选好后点“下载所选画质”才进入下载队列。可以离开应用；通知栏和应用首页均显示进度。
4. 下载完成后从相册的 XSave 文件夹查看，或点记录里的“查看视频”。
5. 也可手动粘贴完整 X / YouTube / 小红书 视频链接。关闭“分享后自动解析”后，分享只填入链接，需手动点“解析并选择画质”。

主安装包适用于主流 64 位 ARM 手机。旧 32 位 ARM 手机使用 armeabi-v7a 版本；x86_64 版本用于兼容的模拟器。

## 画质与音轨

不设分辨率上限，不重新编码。使用 yt-dlp 的 `bestvideo*+bestaudio/best`，强制按 `res,fps,br` 排序：
- 优先更高分辨率，再比较帧率和源码率。
- 同时考虑自带音轨的 MP4 与分开的音视频流，避免仅因优先分流合并而降码率。
- 需要时用 FFmpeg 合并音视频；没有音轨的动画仍可保存。
- 同一推文有多个视频时全部处理。分段缺失时报告错误，不当作完整视频保存。

“最高”指当前接口返回、当前网络和访问权限允许获得的最高质量，不是放大分辨率。

## 任务与存储

- 下载队列串行执行；重复分享正在下载的同一推文不会重复入队。
- 失败或系统中断可重试，已保存的同一任务视频不会再次写入相册。
- 完整文件先写入待发布 MediaStore 项，再提交，避免相册出现半个视频。
- 部分成功会保留成功文件，并提示失败详情。强制停止后不自动启动，需要重新打开并重试。
- 临时片段保存在应用私有存储，用于失败重试；成功后清理。卸载应用会清除这些临时文件，已发布到相册的视频保留。
- Android 13+ 建议允许通知，拒绝通知仍可在应用内看进度。
- 某些系统会限制后台运行；可从首页“后台下载设置”进入电池设置，允许 XSave 后台运行，并在中断后点“继续”。

## 支持范围

支持 x.com / twitter.com 的公开推文链接，包括文字中包含的链接及 /video/1 后缀。链接里的跟踪参数会移除。
当前不导入账号 Cookie，不支持私密推文、付费内容和直播。默认匿名访问对应视频平台，可按需启用第三方备用解析；是否可下载以接口实际可访问的内容为准，不要求购买 X VIP。
视频 CDN 直链不是自动选画质的入口，请分享原推文。应用本身不提供网络代理；手机必须能访问对应的 X / YouTube / 小红书 平台与媒体 CDN。
X 接口变化时可点“更新解析引擎”，通过 GitHub 更新后重试。内置引擎版本为 2026.12.06。

## 隐私

无广告、统计 SDK 或自建后端。默认手机直连 X / YouTube / 小红书 与对应媒体 CDN；引擎更新连接 GitHub。仅在用户开启备用解析且 X 解析失败后连接 FxTwitter，发送推文编号，对方可见请求 IP。
下载记录保存在本机。无需账号密码或整个相册的读取权限，只写入应用新下载的媒体。

## 构建

JDK 17、Android SDK 35、Build Tools 35.0.0、Gradle 8.11.1、AGP 8.9.1。

```powershell
.\gradlew.bat :app:testDebugUnitTest :app:lintDebug :app:assembleDebug
```

首次导入 Android Studio 时配置 SDK 位置（local.properties 不随源码包分发）。
本目录可作为独立 Gradle 项目导入 Android Studio；请自行配置本地 Android SDK。

Release 签名读取本地 signing.properties：
```properties
storeFile=.signing/xsave.jks
storePassword=你的密钥库密码
keyAlias=xsave
keyPassword=你的密钥密码
```
签名私钥与密码不包含在源码 ZIP 中。官方发布私钥仅保留在维护者本地。后续官方 APK 沿用同一签名；自行构建并签名的版本不能覆盖不同签名的官方安装。
没有本地签名配置时，release 产物为未签名 APK。

## 验证

Java 单元测试覆盖分享文字、旧域名、视频后缀、跟踪参数、仿冒域名、无效链接和画质策略。
tests/verify_quality.py 使用真实 yt-dlp 格式选择器测试组合 MP4、分离音轨、4K、帧率和无声视频场景。
tests/verify_media.py 检查实际样例 MP4 的容器结构、分辨率与音视频轨道。
具体执行结果见交付目录的 VALIDATION.md；未执行的设备测试不算通过。

## 开源

应用代码以 GPL-3.0 发布。依赖、源码位置与许可证见 THIRD_PARTY.md 和 LICENSE。
请仅下载你有权保存的内容。


## 功能回归测试

feature-check 是独立包名 app.xsave.featurecheck 的测试程序，与正式应用共享代码和资源，用于 API 28 模拟器验证界面、SQLite、封面和后台服务；正式 APK 仍要求 API 29 / Android 10。
已验证 12 项 instrumentation 测试：旧记录迁移重启、135 条记录与分页、筛选和字面搜索、任务中断恢复、播放列表元数据与封面 URL 校验、视频截帧缓存、历史页面搜索导航、备用开关和 Android Python 插件加载、下载元数据数组转换、YouTube 分享与封面验证、画质选择与待选任务恢复。
另有显式联网测试 NetworkTest：通过开发者提供的代理，运行实际 Android 引擎、FxTwitter 解析插件、元数据转换和下载策略，检查失败推文下载后的 480 × 854 分辨率、音轨、完成记录和本地封面。该测试已通过。
它不验证 Android 10+ 实机的系统省电策略及 MediaStore 发布链路。

`BackgroundTest` 使用仅存在于测试 APK 的组件工厂替换远端元数据解析，并通过本机限速 HTTP 服务传输合成数据；下载服务、原生 yt-dlp、通知按钮、缓存和 Range 续传均为真实实现。测试覆盖后台熄屏传输、通知栏暂停/继续、下载中删除、唤醒锁释放、模拟系统时限回调和迟到进度回调。测试在完整媒体发布前停止，不将合成数据当成有效视频；组件工厂与本地端点不进入正式 APK。

```text
adb shell am instrument -w -e class app.xsave.FeatureTest,app.xsave.BackgroundTest app.xsave.featurecheck.test/android.test.InstrumentationTestRunner
```

测试样例不包含在源码 ZIP 中。运行测试前，将你有权使用的测试视频复制到：
feature-check/src/androidTest/assets/sample.mp4

构建测试包：
~~~
gradlew :feature-check:assembleDebug :feature-check:assembleDebugAndroidTest
~~~
将两个 APK 安装到测试模拟器后运行：
~~~
adb shell am instrument -w -e class app.xsave.FeatureTest app.xsave.featurecheck.test/android.test.InstrumentationTestRunner
~~~
联网测试显式使用你传入的公开推文编号；会将该编号发送给第三方 FxTwitter。可选传入预期尺寸 `-e width 宽 -e height 高`。通过 `-e proxy http://你的测试代理地址:端口` 传入代理：
~~~
adb shell am instrument -w -e class app.xsave.NetworkTest -e tweetId 推文编号 -e proxy http://你的测试代理地址:端口 app.xsave.featurecheck.test/android.test.InstrumentationTestRunner
~~~

YouTube 原生引擎测试：向 NetworkTest 传入 `-e youtubeId 视频编号`（替代 tweetId）；可选 `-e seconds 12` 仅下载前 12 秒用于大体积样例验证，不改变正式应用的完整下载行为。

### 小红书短链接修复（2026-12-15）

先展开官方分享短链接，在跳到登录页之前提取原帖地址；保留访问需要的分享参数。兼容官方登录跳转中的原帖地址，不需要登录账号。限制跳转次数、网络超时和目标域名；暂停或删除后丢弃迟到的解析结果。旧版失败任务可在更新后直接重试。
