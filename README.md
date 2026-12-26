# 山行灯 · ShanXing

把走过的山路，点成一盏灯。

![虚拟山脉上的金色轨迹与阵雨](preview.png)

山行灯把越野路线渲染成桌面分光棱镜可以播放的动画。金色光点沿山路移动，青色线框勾出山脊，阵雨从远处掠过。画面中不放文字和界面，让黑色背景隐入暗处。

**ShanXing** is an offline Python renderer for a prism display. It produces a silent 30-second MJPEG AVI with a glowing trail, a smoothed tracking camera, mist and passing rain. The included demo uses synthetic terrain and a fictional route.

## 快速试播

使用 Python 3.10 或更新版本。在项目目录中运行以下命令。

```sh
python -m pip install -r requirements.txt
python shanxing.py --preview
python shanxing.py
```

第一条渲染命令生成单帧 `build/preview.png`。第二条渲染完整的 `build/RAIN.AVI`，需要几分钟。重复运行会覆盖同名输出。默认示例不需要联网、地图密钥或个人运动记录。

| 播放参数 | 默认值 |
| --- | --- |
| 分辨率 | 320 × 480，竖屏 |
| 格式 | AVI，基线 MJPEG，无音轨 |
| 时长 | 30 秒，15 fps，共 450 帧 |
| 高程倍率 | 2.5，可用 `--height 1.5` 调低 |

## 自己的路线

```sh
python shanxing.py --gpx my-loop.gpx --height 2.5 --out build/my-loop
python shanxing.py --gpx my-loop.gpx --dem terrain.npy --preview
```

- 读取一个 `trkseg` 中的经纬度，按水平距离匀速回放。建议使用闭合路线，开放路线首尾回放时会跳转。当前适合东西、南北跨度分别不超过 20 公里的局部路线。
- 单独传入 GPX 时使用虚拟地形。要显示真实山形，请另备与路线对齐的高程数组。程序不会下载地图，也不会从 GPX 高程推测周围山体。
- `--dem` 读取形状为 `(1075, 1200)` 的 NumPy 二维数组，元素为海拔米数，格距 40 米。以轨迹经纬度包围盒中心为原点，列向东、行向北递增，首个采样点位于西 24 公里、南 19 公里处。北朝上的常规栅格需先重采样并翻转行序。极端高差可能需要调小倍率。
- 仅在本机处理自己信任的文件。发布自制视频前请检查轨迹是否暴露住址或常用地点。

## 放进棱镜

将 AVI 复制到支持上述格式的播放器，开启单文件循环。参考装置采用 ESP32 播放板、竖屏和 70 mm 分光棱镜。先让屏幕中心对准棱镜，再调整周围遮光。如果左右反向，渲染时加 `--mirror`。实际显示方向、亮度和解码速度取决于设备。

本仓库提供视频生成工具，播放器固件和硬件需自备。立体感来自透视、运动视差和前后遮挡，单屏反射的虚像不会随观看者的位置改变视角。

## 验证

```sh
python check_movie.py build/RAIN.AVI
```

验证脚本检查本项目输出的容器、帧率、帧数、索引，并逐帧解码 JPEG。

## 创作

创意与原型由 [baso4555](https://github.com/baso4555) 发起，DeepSeek 与 Codex 辅助实现和迭代。仓库示例仅使用程序生成的数据。
