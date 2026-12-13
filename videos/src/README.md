# 视频生成脚本

本教程的讲解视频全部由代码生成：动画用 Pillow 逐帧绘制，中文配音用离线语音合成模型生成，字幕按旁白自动切分并烧录到画面上，最后用 ffmpeg 合成 MP4。改一句旁白或一个动画，重新运行脚本即可得到新视频。

| 文件 | 作用 |
| --- | --- |
| `engine.py` | 视频引擎：节拍（Beat）、绘图工具、语音合成、字幕、编码 |
| `ch01_methodology.py` | 第 1 章视频的旁白和动画 |
| `ch04_01_redis.py` | 4.1 Redis 视频的旁白和动画 |
| `setup_tts.sh` | 下载语音模型并加入额外词条 |
| `extra_lexicon.txt` | 模型词典里缺少的英文技术词（比如 Redis）的读音 |

## 怎么重新生成

需要 Python 3.10+、ffmpeg，以及一个中文字体（默认使用文泉驿正黑 `/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc`，可以用环境变量 `VIDEO_FONT` 指定其他字体）。

```bash
cd videos/src
pip install -r requirements.txt
bash setup_tts.sh ./models
export TTS_MODEL_DIR=$PWD/models/vits-melo-tts-zh_en

python ch01_methodology.py ../ch01-methodology.mp4
python ch04_01_redis.py ../ch04-01-redis.mp4
```

每个视频大约需要 3 分钟生成，会同时输出一个同名的 `.srt` 字幕文件。

## 写一个新视频

每个视频是一串「节拍」，每个节拍是一段旁白加一个绘图函数：

```python
def b_hello(c: Canvas, p: float) -> None:      # p 是动画进度，从 0 走到 1
    c.title("标题", 1.0)
    c.box(640, 300, 300, 100, "一个方框", BLUE, ease(seg(p, 0, 0.3)))   # 在前 30% 的时间里淡入
    c.line(640, 350, 640, 450, MUTED, 3, seg(p, 0.3, 0.6))              # 接着画出箭头

BEATS = [Beat("这里写旁白，语音有多长，这一段动画就持续多久。", b_hello, new_page=True)]
render(BEATS, "out.mp4")
```

## 关于配音

配音使用开源的 MeloTTS 中英文模型（通过 [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 离线运行），是合成语音，不是真人录音。英文缩写（如 ADR、NX）会按字母读出。
