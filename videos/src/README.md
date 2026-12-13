# 视频生成脚本

本教程的讲解视频全部由代码生成：画面用 pycairo 逐帧绘制（矢量、抗锯齿、半透明），插画用 Noto Color Emoji，中文配音用离线语音合成模型生成，字幕按旁白自动切分并烧录到画面上，最后用 ffmpeg 合成 MP4。改一句旁白或一个动画，重新运行脚本即可得到新视频。

| 文件 | 作用 |
| --- | --- |
| `explainer.py` | 视频引擎：场景、元素、出现时机、语音合成、字幕、编码、预览 |
| `ch01_methodology.py` | 第 1 章「架构选型方法论」视频的旁白和动画 |
| `ch04_01_redis.py` | 4.1 Redis 视频的旁白和动画 |
| `setup_tts.sh` | 下载语音模型，并把 `extra_lexicon.txt` 里的词条追加进模型词典 |
| `extra_lexicon.txt` | 模型词典里缺少的英文技术词（比如 Redis）的读音 |

## 环境准备

需要 Python 3.10+、ffmpeg、cairo 系统库、一个中文字体和彩色 emoji 字体。Debian / Ubuntu 上：

```bash
apt install ffmpeg libcairo2-dev pkg-config fonts-wqy-zenhei fonts-noto-color-emoji
cd videos/src
pip install -r requirements.txt          # pycairo 要靠上面的 libcairo2-dev 和 pkg-config 编译
bash setup_tts.sh ./models               # 下载 MeloTTS 模型，并追加 extra_lexicon.txt 里的词条
export TTS_MODEL_DIR=$PWD/models/vits-melo-tts-zh_en
```

字体可以用环境变量换掉：`VIDEO_FONT_FAMILY`（正文，默认 `WenQuanYi Zen Hei`）、`VIDEO_MONO_FAMILY`（代码，默认 `WenQuanYi Zen Hei Mono`）、`VIDEO_EMOJI_FONT`（emoji 字体文件路径，默认 `/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf`）。

## 预览和生成

先预览，再生成。预览不合成语音，按估算时长画出每个节拍结束时的画面，拼成一张总览图，几秒钟就能检查整个视频的布局：

```bash
python ch01_methodology.py --preview /tmp/ch01.png
python ch04_01_redis.py --preview /tmp/redis.png
```

确认布局没问题后正式生成，会同时输出一个同名的 `.srt` 字幕文件：

```bash
python ch01_methodology.py ../ch01-methodology.mp4
python ch04_01_redis.py ../ch04-01-redis.mp4
```

每个视频 6 到 7 分钟，在 4 核机器上大约要十几分钟生成。`TTS_THREADS` 设置语音合成用的线程数（默认 2）。

## 写一个新视频

一个视频由若干场景（一页画面）组成。场景里用 `say()` 说一段旁白（一个节拍），再用 `add()` 往画面里放元素。`at` 决定元素什么时候出现：

- `at="备菜台"`：旁白念到「备菜台」这几个字时出现（按字数比例估算时间）
- `at=0.3`：这段旁白进行到 30% 时出现
- 不写 `at`：本节拍里没指定时间的元素自动均匀错开出现

```python
from explainer import BLUE, GREEN, Arrow, Card, Flow, Video

v = Video("第 9 章 · 示例", "第 9 章 示例", accent=BLUE, accent2=GREEN)
v.cover("示例", "一句话副标题", "这一节讲一个例子。", icons=["🍜", "⚡"])

s = v.scene("页面标题", "小字说明")
s.say("用户先访问应用，应用再去查缓存。")
app = s.add(Card(300, 360, 220, 100, "应用", icon="🧑‍💻", color=BLUE), at="用户")
cache = s.add(Card(900, 360, 220, 100, "缓存", icon="⚡", color=GREEN), at="查缓存")
arrow = s.add(Arrow(app, cache, BLUE, label="查询"), at="查缓存")
s.add(Flow(arrow, BLUE, once=True, icon="📨"), at="查缓存")

if __name__ == "__main__":
    v.main("../ch09-example.mp4")
```

常用元素（参数见 `explainer.py` 里各类的说明）：

| 元素 | 用途 |
| --- | --- |
| `Card` | 带图标、标题、小字的卡片，最常用 |
| `Node` | 架构图里的节点（大图标加名字） |
| `Panel` | 带标签的分组背景框 |
| `Arrow` | 箭头，可弯曲、虚线、双向、带标签 |
| `Flow` | 沿箭头流动的数据包，可以只流一次（`once=True`） |
| `Emoji` | emoji 插画，可以上下浮动 |
| `Bubble` | 对话气泡 |
| `Text`、`Line`、`Rect` | 文字、线、矩形 |
| `Code` | 代码面板（语法高亮、逐字打出），配合 `scene.focus()` 高亮某几行 |
| `scene.bullets()` | 逐条出现的要点列表 |
| `scene.table()` | 逐行出现的对比表 |
| `scene.tree()` | 逐层展开的决策树 |
| `Bars` | 横向条形图 |
| `Counter` | 从一个数滚动到另一个数 |
| `Mark` | 打勾或打叉 |
| `Pulse` | 在某个元素周围闪一圈，提醒观众看这里 |

`scene.hide(元素, at=...)` 让元素在指定时刻淡出。画布是 1280×720：标题栏占 y < 110，字幕占 y > 630，内容放在两者之间，左右各留 40 像素。

## 关于配音

配音使用开源的 MeloTTS 中英文模型（通过 [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 离线运行），是合成语音，不是真人录音。英文缩写（如 ADR、QPS）会按字母读出。

模型词典里没有的英文词会读错。遇到这种情况，把读音按词典的格式加进 `extra_lexicon.txt`，再运行一次 `bash setup_tts.sh ./models`，脚本会把还没有的词条追加到模型的 `lexicon.txt` 里。
