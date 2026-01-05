# Honkai: Star Rail Bilibili Crawler

本仓库提供一个用于抓取哔哩哔哩上“崩坏：星穹铁道”相关视频及其弹幕信息的脚本，并对抓取结果进行简单的可视化分析。

## 功能概述

- 通过哔哩哔哩开放接口搜索指定关键词的视频。
- 获取视频的基础信息（标题、作者、发布时间、播放量、三连数据等）。
- 根据视频 `cid` 下载对应的弹幕内容。
- 将视频信息与弹幕整合并保存为 JSON 文件。
- 对播放量 Top10 和弹幕高频词生成可视化图表。

## 快速开始

### 1. 安装依赖

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> 可选：如果需要更好的中文分词效果，请安装 `jieba`：
>
> ```bash
> pip install jieba
> ```

### 2. 运行爬虫

```bash
python main.py --keyword "崩坏 星穹铁道" --max-videos 15 \
  --output data/honkai_star_rail.json \
  --figures-dir visualizations
```

命令执行完成后将得到：

- `data/honkai_star_rail.json`：包含视频和弹幕的原始数据。
- `visualizations/view_counts.png`：播放量 Top10 柱状图。
- `visualizations/danmaku_frequency.png`：弹幕高频词柱状图。

## 注意事项

- 哔哩哔哩接口可能会因请求频率或地域限制而返回错误，请适当控制请求频率并在必要时使用代理。
- 弹幕接口返回 XML 数据，若某些视频没有弹幕或被限制访问，脚本会跳过这些视频并记录日志。
- Matplotlib 若无法显示中文，请安装包含中文字体的字体包后重新运行脚本。

## 数据结构

输出 JSON 文件中每个元素的结构如下：

```json
{
  "bvid": "BV1xxxxxxx",
  "title": "视频标题",
  "description": "视频简介",
  "author": "UP 主",
  "publish_time": "2024-01-01T12:00:00",
  "duration": 123,
  "view_count": 123456,
  "danmaku_count": 789,
  "like_count": 4567,
  "favorite_count": 890,
  "coin_count": 321,
  "share_count": 123,
  "tags": ["崩坏：星穹铁道", "攻略"],
  "danmaku": ["弹幕1", "弹幕2", "..."]
}
```

## 可视化结果

所有图表将输出至 `visualizations/` 目录，可根据需要进一步扩展分析逻辑，例如词云、时间序列分析等。

## 许可证

本项目以 MIT License 发布，详见 [LICENSE](LICENSE) 文件。
