# 参与开发

欢迎提交 Issue 或 Pull Request。提交前请阅读 README 的支持范围，并使用独立测试目录。

仓库根目录为 Windows 桌面项目，`android/` 为独立的 Android Gradle 项目。Android 构建、测试和签名说明见 [android/README.md](android/README.md)。官方签名私钥不在仓库中，也不要放入 Issue、PR 或 Release 附件。

## 开发与测试

使用 Windows x64 / Python 3.12，按 README 创建虚拟环境及安装依赖。核心与界面回归测试均不访问 X：

```powershell
python tests/test_core.py
python tests/test_ui.py
```

手动联网测试只使用你有权下载的推文，并显式传入链接：

```powershell
python tools/fetch_vendor.py
python tests/live_download.py --root .test-live --url "https://x.com/USERNAME/status/TWEET_ID" --fallback
```

`--fallback` 会启用第三方 FxTwitter；需要代理时增加 `--proxy http://127.0.0.1:7890`。

Issue 请提供系统版本、应用版本、复现步骤和脱敏错误。不要上传账号密码、Cookie、代理凭据、数据库、私密推文或个人下载历史。

## 发布

Windows 标签沿用 `v1.0.0` 格式；Android 使用 `android-v1.1.1` 格式并单独上传 APK。维护首页的平台下载表，避免跨平台的“latest”链接指向错误安装包。

1. 更新 `xsave/__init__.py`、`version.txt`、README 中的版本信息。
2. 运行回归测试，在独立数据目录验证打包程序。
3. 使用 `python -m PyInstaller --noconfirm XSave.spec` 构建。
4. 将 `dist/XSave`、README、LICENSE、THIRD_PARTY 和验证说明打包，生成 SHA-256 校验文件。
5. 提交代码、创建版本标签，在 GitHub Releases 上传 ZIP 与校验文件。不要将 EXE、下载视频或历史数据库提交到仓库。

升级引擎或 FFmpeg 时，核对官方发行来源与校验值，再更新 `tools/fetch_vendor.py` 和 THIRD_PARTY。滚动地址若更新导致校验失败，脚本会停止；请使用经过核验的版本，避免移除校验。

提交代码需与 GPL-3.0 兼容，第三方组件保留原许可证及来源说明。
