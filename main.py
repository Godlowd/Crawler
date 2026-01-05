"""Bilibili video and danmaku crawler for Honkai: Star Rail.

This script searches for videos related to the given keyword on Bilibili,
collects video level metadata, downloads danmaku (bullet comments) for each
video, stores the combined dataset on disk and generates a couple of simple
visualisations to better understand the data.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from collections import Counter
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Dict, Iterable, List, Optional
from xml.etree import ElementTree

import matplotlib.pyplot as plt
import requests

try:  # Optional dependency that improves Chinese word segmentation.
    import jieba  # type: ignore
except ImportError:  # pragma: no cover - the fallback is tested instead.
    jieba = None


@dataclass
class VideoRecord:
    """Container object holding the data we capture for each video."""

    bvid: str
    title: str
    description: str
    author: str
    publish_time: datetime
    duration: int
    view_count: int
    danmaku_count: int
    like_count: int
    favorite_count: int
    coin_count: int
    share_count: int
    tags: List[str]
    danmaku: List[str]

    def to_json_ready(self) -> Dict[str, object]:
        """Convert the dataclass into a JSON serialisable dictionary."""

        payload = asdict(self)
        payload["publish_time"] = self.publish_time.isoformat()
        return payload


class BilibiliCrawler:
    """Crawler that collects video metadata and danmaku from Bilibili."""

    SEARCH_URL = "https://api.bilibili.com/x/web-interface/search/type"
    VIEW_URL = "https://api.bilibili.com/x/web-interface/view"
    DANMAKU_URL = "https://api.bilibili.com/x/v1/dm/list.so"

    def __init__(
        self,
        keyword: str,
        *,
        max_videos: int = 10,
        session: Optional[requests.Session] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self.keyword = keyword
        self.max_videos = max_videos
        self.session = session or requests.Session()
        self.logger = logger or logging.getLogger(__name__)
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                ),
                "Referer": "https://www.bilibili.com/",
                "Accept": "application/json, text/plain, */*",
            }
        )

    def crawl(self) -> List[VideoRecord]:
        """Return a list of :class:`VideoRecord` objects for the keyword."""

        videos: List[VideoRecord] = []
        for video_summary in self._search_videos():
            if len(videos) >= self.max_videos:
                break

            try:
                detail = self._fetch_video_detail(video_summary["bvid"])
                danmaku = self._fetch_danmaku(detail["cid"])
            except Exception as exc:  # pragma: no cover - requires network
                self.logger.warning("Skipping %s because %s", video_summary["bvid"], exc)
                continue

            record = VideoRecord(
                bvid=video_summary["bvid"],
                title=_clean_html(video_summary["title"]),
                description=_clean_html(detail.get("desc", "")),
                author=video_summary["author"],
                publish_time=datetime.fromtimestamp(detail.get("pubdate", 0)),
                duration=detail.get("duration", 0),
                view_count=detail.get("stat", {}).get("view", 0),
                danmaku_count=detail.get("stat", {}).get("danmaku", 0),
                like_count=detail.get("stat", {}).get("like", 0),
                favorite_count=detail.get("stat", {}).get("favorite", 0),
                coin_count=detail.get("stat", {}).get("coin", 0),
                share_count=detail.get("stat", {}).get("share", 0),
                tags=detail.get("tags", []),
                danmaku=danmaku,
            )
            videos.append(record)
            self.logger.info("Captured %s (%s danmaku)", record.title, len(record.danmaku))

        return videos

    # ------------------------------------------------------------------
    # Networking helpers
    def _search_videos(self) -> Iterable[Dict[str, object]]:
        page = 1
        while True:
            params = {
                "search_type": "video",
                "keyword": self.keyword,
                "page": page,
                "page_size": min(30, self.max_videos),
            }
            data = self._request_json(self.SEARCH_URL, params)
            result = data.get("data", {}).get("result")
            if not result:
                return

            for item in result:
                if item.get("result_type") != "video":
                    continue
                for video in item.get("data", []):
                    yield video
                    if page * params["page_size"] >= self.max_videos:
                        return

            page += 1

    def _fetch_video_detail(self, bvid: str) -> Dict[str, object]:
        params = {"bvid": bvid}
        data = self._request_json(self.VIEW_URL, params)
        if "data" not in data:
            raise ValueError(f"No detail information returned for {bvid}")

        payload: Dict[str, object] = data["data"]
        if payload.get("pages"):
            payload["cid"] = payload["pages"][0].get("cid")
        return payload

    def _fetch_danmaku(self, cid: int) -> List[str]:
        params = {"oid": cid}
        response = self.session.get(self.DANMAKU_URL, params=params, timeout=15)
        response.raise_for_status()
        root = ElementTree.fromstring(response.content)
        danmaku = [node.text.strip() for node in root.findall("d") if node.text]
        return danmaku

    def _request_json(self, url: str, params: Dict[str, object]) -> Dict[str, object]:
        response = self.session.get(url, params=params, timeout=15)
        response.raise_for_status()
        return response.json()


# ----------------------------------------------------------------------
def configure_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
    )


def save_dataset(records: Iterable[VideoRecord], output_path: str) -> None:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    serialised = [record.to_json_ready() for record in records]
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(serialised, fh, ensure_ascii=False, indent=2)


# ----------------------------------------------------------------------
def _tokenise(text: str) -> List[str]:
    if not text:
        return []

    if jieba is not None:
        return [token.strip() for token in jieba.cut(text) if len(token.strip()) > 1]

    candidates = re.findall(r"[\u4e00-\u9fff]{2,}", text)
    ascii_tokens = re.findall(r"[A-Za-z]{2,}", text)
    return candidates + [token.lower() for token in ascii_tokens]


def _prepare_font() -> None:
    available_fonts = {font.name for font in plt.font_manager.fontManager.ttflist}
    for desired in ("SimHei", "Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC"):
        if desired in available_fonts:
            plt.rcParams["font.sans-serif"] = [desired]
            break
    plt.rcParams["axes.unicode_minus"] = False


def analyse_and_visualise(records: List[VideoRecord], output_dir: str) -> None:
    if not records:
        raise ValueError("No data available to analyse. Run the crawler first.")

    os.makedirs(output_dir, exist_ok=True)
    _prepare_font()

    top_videos = sorted(records, key=lambda item: item.view_count, reverse=True)[:10]
    titles = [video.title for video in top_videos]
    views = [video.view_count for video in top_videos]

    plt.figure(figsize=(12, 6))
    bars = plt.bar(range(len(titles)), views, color="#1f77b4")
    plt.xticks(range(len(titles)), titles, rotation=30, ha="right")
    plt.ylabel("播放量")
    plt.title("崩坏：星穹铁道相关视频播放量 Top 10")
    plt.tight_layout()

    for bar, view in zip(bars, views):
        plt.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{view:,}", ha="center", va="bottom", fontsize=8)

    view_path = os.path.join(output_dir, "view_counts.png")
    plt.savefig(view_path)
    plt.close()

    danmaku_counter: Counter[str] = Counter()
    for record in records:
        for comment in record.danmaku:
            danmaku_counter.update(_tokenise(comment))

    most_common = danmaku_counter.most_common(30)
    if not most_common:
        return

    tokens, frequencies = zip(*most_common)
    plt.figure(figsize=(12, 6))
    plt.bar(range(len(tokens)), frequencies, color="#ff7f0e")
    plt.xticks(range(len(tokens)), tokens, rotation=45, ha="right")
    plt.ylabel("出现次数")
    plt.title("弹幕高频词统计")
    plt.tight_layout()

    freq_path = os.path.join(output_dir, "danmaku_frequency.png")
    plt.savefig(freq_path)
    plt.close()


# ----------------------------------------------------------------------
def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--keyword",
        default="崩坏 星穹铁道",
        help="Keyword used in the Bilibili search query.",
    )
    parser.add_argument(
        "--max-videos",
        type=int,
        default=10,
        help="Maximum number of videos to crawl.",
    )
    parser.add_argument(
        "--output",
        default=os.path.join("data", "honkai_star_rail.json"),
        help="File used to persist the raw dataset.",
    )
    parser.add_argument(
        "--figures-dir",
        default="visualizations",
        help="Directory used to store generated figures.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging output.",
    )
    return parser.parse_args(argv)


# ----------------------------------------------------------------------
def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    configure_logging(args.verbose)

    crawler = BilibiliCrawler(args.keyword, max_videos=args.max_videos)
    logging.info("Starting crawl for keyword '%s'", args.keyword)
    records = crawler.crawl()
    logging.info("Collected %d videos", len(records))

    save_dataset(records, args.output)
    logging.info("Dataset saved to %s", args.output)

    analyse_and_visualise(records, args.figures_dir)
    logging.info("Visualisations stored in %s", args.figures_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))


def _clean_html(text: str) -> str:
    """Remove HTML tags used in the Bilibili search response."""

    return re.sub(r"<[^>]+>", "", text or "")
