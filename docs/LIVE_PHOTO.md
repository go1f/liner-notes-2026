# 多图 → 一张 Live Photo

把八张海报变成可长按播放的实况照片。默认静音、3 秒、30 fps、1080 像素宽；可选干净切换或短淡入淡出，可以指定任意一张作为静态封面。

## 一条命令

先按 README 生成八张 PNG，然后在项目根目录执行：

```bash
python3 scripts/export_live_photo.py --cover 7 --transition fade
```

`--cover 7` 指第七张，也就是本项目示例的「张惠雅 Regen C.」。输出位于 `output/live-photo/`：

- `LINER-NOTES.JPG`：带配对标识的静态封面。
- `LINER-NOTES.MOV`：带相同标识及关键帧时间的短视频。
- `validation.json`：标识、时长、帧序列和 PhotoKit 验证结果。
- `live-photo.zip`：上述文件及导入说明的打包。

Live Photo 在图库里是一张资源，导出时由照片和视频两个配对文件组成。单独发送 JPG 会失去动态部分。

## 导入到 iPhone

解压 ZIP，在 macOS「照片」中**同时导入 JPG 和 MOV**，确认显示 LIVE；再从「照片」通过 AirDrop 发送到 iPhone，或使用 iCloud 照片同步。请在目标设备确认播放效果，聊天软件、上传服务或单独传图可能丢失配对信息。

脚本直接用 PhotoKit 从文件验证，不会读取或写入你的照片图库，也不会替你导入。macOS 上验证通过不等于所有第三方传输渠道都会保留 Live Photo。

## 自定义

```bash
# 指定图片顺序，第二张作为封面；不同尺寸采用等比留边，不拉伸、不裁剪
python3 scripts/export_live_photo.py --cover 2 --output output/my-live \
  /path/to/a.jpg /path/to/b.png /path/to/c.jpg

# 改变时长和分辨率；使用新目录，避免覆盖
python3 scripts/export_live_photo.py --cover 7 --transition fade --duration 4 --width 1440 \
  --output output/live-photo-large
```

支持 2—30 张图片，2—6 秒，宽度为 320—2160 的偶数。3 秒放八张是快速翻阅，无法逐页读完长文字；原始 PNG 仍适合阅读。照片和视频均按指定宽度输出，比例以封面为准。

图片严格按输入顺序从第一张播放到最后一张，选择封面不会改变顺序。关键帧时间位于所选图片的停留区间：八张图片、3 秒、第七张封面时约为 2.43 秒。`--transition cut` 为直接切换，`--transition fade` 在每次换图时用约 0.1 秒交叉淡化，其余时间清晰停留，不缩放或裁剪。

## 系统与实现

需要 macOS 13+ 和 Apple Command Line Tools（`swiftc`）。缺少工具时执行 `xcode-select --install`，按系统提示安装。Python 包装器只使用标准库；首次运行编译 Swift 源码，缓存放在被 Git 忽略的 `output/.native/` 中。

实现使用 AVFoundation、ImageIO 和 PhotoKit：

1. 为 JPG 的 Apple Maker 字典和 MOV 的 content identifier 写入同一个 UUID。
2. 在 MOV 的元数据轨道写入 `com.apple.quicktime.still-image-time`。
3. 回读标识和关键帧时间，调用 `PHLivePhoto.request` 验证配对后才打包。

相关 Apple 文档：[Live Photo 配对标识](https://developer.apple.com/documentation/avfoundation/avcapturephotosettings/livephotomoviemetadata)、[从资源文件加载 Live Photo](https://developer.apple.com/documentation/photos/phlivephoto/request(withresourcefileurls:placeholderimage:targetsize:contentmode:resulthandler:))。

新 SDK 可能对兼容旧版 macOS 的 AVFoundation API 显示弃用提示；当前实现保留这些 API 以支持较早系统，不依赖新系统专属的编码接收器。已在本机生成并通过 PhotoKit 检查；尚未在每个 macOS / iOS 版本上验证。

## 本版验证

- 八张真实海报导出，第七张 Regen C. 为静态封面。
- 90 帧、3 秒、1080 × 1350，关键帧时间约为 2.43 秒。
- PhotoKit 接受，JPG/MOV 配对标识一致，八张图片按 1→8 顺序进入序列。
- 解码八张停留画面，与各原海报比较，验证 1→8 顺序、封面方向与内容；另外核对淡化中间帧确为前后两张混合。
- 非法封面编号与已有输出均拒绝执行，避免误覆盖。
