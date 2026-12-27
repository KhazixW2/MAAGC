# MAAGC 安卓测试包

参考 [M9A 的安卓方案](https://github.com/MAA1999/M9A/tree/9f4be6d22ebe688165b3af3475413686745bd94b/Android)，用 [MaaFwApp](https://github.com/Aliothmoon/MaaFwApp/tree/ab140cec6638a7a26d6fe28d1db896069237183d) 封装项目资源和 Python Agent。外壳固定在升级 MaaFramework 6 之前，以匹配项目的 5.14.3。安卓预览版在 [GitHub Releases](https://github.com/KhazixW2/MAAGC/releases) 单独发布，使用调试签名，建议在模拟器中试用。暂不接入 Mirror 酱更新。

## 试用

下载安卓预览版的 universal-debug.apk，核对发布页的 SHA-256 后安装。支持 Android 9 及以上的 arm64-v8a、x86_64。启动 Shizuku 并授权，或在已获取 Root 权限的设备上选择 Root 模式。游戏包名为 com.lms.knight。

### 在 MuMu 12 上使用虚拟屏

在 Android 12、x86_64、1080×1920 的 MuMu 上已验证 Root 后台模式。主屏可以留在 MAAGC 或模拟器桌面，游戏在 720×1280 的虚拟屏运行。其他设备和 Shizuku 模式仍需验证。

1. 首页选择 Root，按提示授权，等服务状态变为「就绪」。选择「仅此次」后，服务重启时可能要重新授权。
2. 在首页开启「后台模式」，使用 720×1280 竖屏。到「任务」新建配置，添加「启动游戏」，点「开始任务」。
3. 确认预览中出现大地图。手动停止后界面也可能显示绿色对勾，核验时再检查 `pi/debug/maafw.log` 中的 `GameMainWindow` 识别成功和 `GameStartUp` 任务完成记录。
4. 测试「每日礼包和密令」时，点任务名称展开选项。新任务默认勾选「购买市场折扣物品」，只领免费奖励时请取消该项，只保留「商城免费礼包」和「悬赏令领取」。已领取或达到上限时会关闭提示并返回大地图。

如需前台模式，在首页关闭「后台模式」，保持 9:16 竖屏。任务页底部的启动按钮会灰显。点「快捷选项」→「打开操作面板」，点击屏幕边缘的悬浮球，在面板内点「开始任务」。

### 推年计划

以大地图的年月为起点。选择「60个月」推进 5 年，程序按日历变化累计，跨年、步行和战斗恢复时都会核对月份。中途手动停止后再启动会重新计数。安卓包关闭了任务板的水晶刷新，找不到合适委托时会按重试上限停止。若不需要额外采购，请关闭「开启3月启航节购买」并清空「市场定时采购」。

开启「5月城堡相亲」后，程序在春林节检查角色，跳过星标、正在约会、年龄不明或年满 45 岁的角色。「聊天相亲」会根据特征筛选对象。可以在 `pi/debug/custom` 中核对候选人、尝试和回信记录，婚礼须单独核对。关闭「自动接受佣兵」会取消新的入团申请。

MuMu 上用包名启动时，游戏启动器曾将任务带回主屏，导致两个游戏 Activity 实例和 `AppActivity.createSkipMovieButton` 崩溃。为此，`stage.py` 只在 Android 打包副本里将官服启动目标改为 `com.lms.knight/org.cocos2dx.lua.AppActivity`，并在点击「进入游戏」后等待至少 8 秒，避免加载期间重复点击。若游戏更新后无法启动，先检查该 Activity 是否仍可直接启动。

## 构建

在仓库根目录运行。需要 Git、JDK 17、带 pip 的 Python 3.12、Android SDK 平台 37.0、Build Tools 36.0.0、CMake 3.22.1 和 NDK 26.1.10909125。设置 ANDROID_HOME 指向 SDK，ANDROID_NDK_HOME 指向 SDK 内的 ndk/26.1.10909125 目录。外壳的 local.properties 优先于环境变量，请避免在其中指定其他项目或单架构。

~~~sh
git submodule update --init --recursive Android/MaaFwApp assets/MaaCommonAssets
python Android/build.py
~~~

只改了任务、界面或 Python 业务逻辑时，可以运行 python Android/build.py --reuse-runtime。修改原生代码、框架或依赖后要重新完整构建。输出为 Android/MAAGC-android-universal-debug.apk。也可以手动运行 GitHub Actions 的 Build Android APK，工件使用调试签名，不会上传 Release。不同机器的调试签名可能不同。

## 适配范围

- stage.py 将资源、中文 OCR、表格和 Agent 复制到独立的 stage 目录。android_main.py 直接启动 Agent，跳过桌面环境安装流程。
- Python 3.13.15 内核自带 maafw 和 NumPy，另装 loguru。当前运行路径不需要 jsonschema。新增 Python 依赖时同步检查 build.py。
- build_vision.py 只提取 OpenCV 4.12.0 AAR 的头文件，vision.cpp 链接框架自带的 libopencv_world4.so。cv2.py 仅覆盖当前业务用到的接口，新增调用或升级框架时需检查兼容性。
- portrait.patch 取自 [MaaGumballs 外壳的竖屏改动](https://github.com/Darknessbeer/MaaFwApp/commit/a07b0ad1d95563b7770d202002c5fa4a5b7356f6)，构建时临时应用，完成后还原。只修改分辨率校验和全屏预览方向。
- native.patch 声明 MuMu 的超级用户权限，并保留原始的 libfastdeploy_ppocr.so 与 libopencv_world4.so。NDK r26 的 llvm-strip 会破坏这两份预编译库的加载段对齐，可能报 `empty/missing DT_HASH/DT_GNU_HASH`。构建脚本会逐个架构比对 APK 内的文件和原始库。
- pi-install.patch 将包内资源压缩包的 CRC 和应用版本号一起写入 `pi.version`。同一版本覆盖安装后，如果资源有变化，首次启动会重新解包，已保存的任务配置会保留。
- smoke.py 用于 Android 端独立测试。将它临时放在解包后的 agent 目录，按 profile.yaml 配置运行时环境变量，从资源根目录使用包内解释器执行 agent/smoke.py。测试加载资源及合成图片的颜色、连通域、位移与 PNG 编解码。AgentServer 需在另一个进程验证。
