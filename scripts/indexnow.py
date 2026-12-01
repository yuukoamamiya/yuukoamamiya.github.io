#!/usr/bin/env python3
"""把站点 URL 提交给 IndexNow（Bing / Yandex / Seznam 共用）。

ChatGPT Search 等回答引擎主要吃 Bing 索引，所以推送 Bing 比等它自己来抓更有效。
密钥文件是 static/<KEY>.txt，IndexNow 会去 https://<host>/<KEY>.txt 校验。

用法：
    python scripts/indexnow.py --recent 5      # 只提交 RSS 里最近 5 篇（发新文后最常用）
    python scripts/indexnow.py                 # 提交 public/sitemap.xml 里的全部 URL
    python scripts/indexnow.py --dry-run       # 只打印要提交的 URL
    python scripts/indexnow.py <url> [...]     # 手动指定 URL

需要先本地构建（hugo）让 public/ 里存在 sitemap.xml / index.xml。
"""

import argparse
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

KEY = "397059eef50d6ce1863726b4a30a8dc8"
ENDPOINT = "https://api.indexnow.org/indexnow"
ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"


def urls_from_sitemap(path):
    tree = ET.parse(path)
    return [loc.text.strip() for loc in tree.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc") if loc.text]


def urls_from_rss(path, count):
    tree = ET.parse(path)
    links = [item.findtext("link") for item in tree.iter("item")]
    return [link.strip() for link in links if link][:count]


def submit(urls):
    host = urlsplit(urls[0]).netloc
    payload = {
        "host": host,
        "key": KEY,
        "keyLocation": f"https://{host}/{KEY}.txt",
        "urlList": urls,
    }
    request = Request(
        ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urlopen(request, timeout=30) as response:
        print(f"IndexNow: HTTP {response.status} {response.reason}，已提交 {len(urls)} 个 URL")


def main():
    parser = argparse.ArgumentParser(description="提交 URL 到 IndexNow")
    parser.add_argument("--recent", type=int, metavar="N", help="只提交 RSS 里最近 N 篇（默认提交 sitemap 全部 URL）")
    parser.add_argument("--dry-run", action="store_true", help="只打印，不真的提交")
    parser.add_argument("urls", nargs="*", help="手动指定的 URL")
    args = parser.parse_args()

    if args.urls:
        urls = args.urls
    elif args.recent:
        source = PUBLIC / "index.xml"
        if not source.exists():
            sys.exit(f"找不到 {source}，请先运行 hugo 构建")
        urls = urls_from_rss(source, args.recent)
    else:
        source = PUBLIC / "sitemap.xml"
        if not source.exists():
            sys.exit(f"找不到 {source}，请先运行 hugo 构建")
        urls = urls_from_sitemap(source)

    if not urls:
        sys.exit("没有可提交的 URL")

    key_file = ROOT / "static" / f"{KEY}.txt"
    if not key_file.exists():
        print(f"警告：缺少密钥文件 {key_file}，IndexNow 会校验失败", file=sys.stderr)

    print(f"共 {len(urls)} 个 URL：")
    for url in urls:
        print(f"  {url}")

    if args.dry_run:
        print("--dry-run：未提交")
        return

    try:
        submit(urls)
    except HTTPError as error:
        body = error.read().decode("utf-8", "replace")
        sys.exit(f"IndexNow 返回 {error.code}：{body}")
    except URLError as error:
        sys.exit(f"请求失败：{error.reason}")


if __name__ == "__main__":
    main()
