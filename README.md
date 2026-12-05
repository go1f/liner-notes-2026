# LINER NOTES

把自己的 Apple Music 年度数据，做成八张有个性的唱片内页。

Python 脚本排版、原始唱片封面、可编辑 JSON。macOS 默认使用 SF Pro 与苹方，不使用 AI 生成海报像素。

![八张海报预览](examples/preview.jpg)

## 先看清这份示例

这是 **2026 年截至 12 月 5 日** 的个人回顾，完整月榜覆盖 1—11 月，12 月尚未纳入。示例经过原始采集数据核对；[评审记录](docs/REVIEW.md)说明哪些是事实、哪些是策展表达。

- Apple 官方年度榜与个人策展榜分别呈现，不能互换名次。
- 月度前五艺人份额由分钟数计算；它衡量集中度，不能直接证明流派或性格。
- 原始逐次播放事件不完整，不生成首次聆听、跳过率、日历热力图等无依据指标。
- 这是一套可编辑的八张海报模板，并非通用的自动账户采集工具。换年份、月份数量、人物数量或长文案，需要同时调整脚本版式。

## 生成示例

推荐 macOS、Python 3.11+。从仓库根目录运行：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/validate_data.py
python scripts/fetch_artwork.py
python render.py
```

输出在 `output/`：八张 2160 × 2700 PNG、`preview.jpg`、`posters.zip`、`alignment-verification.json`。封面下载需要联网；已有文件时会校验本地 SHA-256。来源发生变化会停止，需人工核对，不自动换图。

苹方会从 macOS 字体目录自动发现，SF Pro 使用系统 `SFNS.ttf`。不分发 Apple 字体；其他系统需自行提供具有使用许可的字体：

```bash
python render.py --sans-font /path/to/latin.ttf --cjk-font /path/to/chinese.ttf
```

替代字体会改变字面大小和换行，应重新目视检查。示例预览是在 macOS 上使用 SF Pro / PingFang SC 生成的。

## 新玩法：多图合成 Live Photo

在 macOS 上，生成 PNG 后运行：

```bash
python3 scripts/export_live_photo.py --cover 7 --transition fade
```

八张图片按 1→8 顺序淡入淡出，第七张「张惠雅 Regen C.」作为静态封面；默认 3 秒。导出配对 JPG/MOV，并用 Apple PhotoKit 验证。需要 Apple Command Line Tools，首次运行自动编译本地 Swift 导出器。[导入到 iPhone 与自定义参数](docs/LIVE_PHOTO.md)。

## 换成自己的回顾

1. 按[数据准备清单](docs/DATA.md)收集年度和各月 Replay，注明截止日期。资料库入库时间只作为收藏线索。
2. 复制 `data/example.json` 为 `data/local/mine.json`，替换数据、人物、封面相对路径及策展文案。`data/local/` 默认不提交。
3. 把自己的封面放在 `assets/`。保留原始比例，核对正式专辑版本和艺人名字；`artwork-sources.json` 只是示例来源，自己的封面不需要沿用示例下载器。
4. 运行验证和渲染，然后逐张检查长标题、名字、封面、留白与脚注。

```bash
python scripts/validate_data.py --data data/local/mine.json
python render.py --data data/local/mine.json --root assets --output output/mine
```

脚本中的标题、色彩、坐标和部分版式说明文字仍由 `render.py` 控制。例如当前的 NEW OBSESSION 统计区间为 9—11 月，NOVEMBER 为 11 月；换主题时必须连同这些文案一起修改。JSON 中的数值会用于渲染，但代码不会替你判断个人榜或审美画像是否合理。

## 八个章节

| 海报 | 内容 | 性质 |
|---|---|---|
| YOUR YEAR IN SOUND | 分钟数、年度前三 | 官方年度摘要 |
| HEAVY ROTATION | 用户确认的个人排行 | 手工策展，不伪造评分 |
| TASTE IN MOTION | 月度前五艺人分钟份额 | 可复算的集中度 |
| NEW OBSESSION | 秋季艺人月榜、入库变化 | 来源不同，分别解释 |
| SIDE B | 三张私人选择 | 策展，不等同连续播放证明 |
| NOVEMBER WITHOUT BORDERS | 11 月歌曲前四 | 官方榜次＋编辑风格注释 |
| ONE DAY ALL YEAR | 一位艺人的持续陪伴 | 月榜证据＋个人榜名次 |
| SOUND PORTRAIT | 当下听觉自画像 | 用户选择的隐喻 |

## 数据与素材边界

仓库只含经挑选的示例汇总，不含账户信息、完整播放历史、资料库数据库、音频或 Apple 数据副本。示例封面按[来源清单](data/artwork-sources.json)从公开地址下载，原始封面文件不随源码提交。预览包含唱片封面，相关权利归原权利人；Apple Music、Replay、SF Pro 和苹方属于各自权利人。本项目为个人独立作品，与 Apple 无关联，不表示官方授权或背书。

代码采用 MIT 许可；许可不覆盖第三方封面、商标和字体。公开自己的版本前，请检查示例、截图和提交历史里是否包含不想公开的听歌信息。
