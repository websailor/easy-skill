"""
知乎收藏夹抓取 - 统一入口

用法:
  python fetch.py <收藏夹URL或ID> [Vault路径] [--list-only]

参数:
  <收藏夹URL或ID>   必填。完整 URL 或纯数字 ID
  [Vault路径]       可选。Obsidian Vault 根目录，默认 F:\\WorkBuddy\\知乎收藏夹
  --list-only       可选。只抓列表，不下载正文

示例:
  python fetch.py 32063177
  python fetch.py https://www.zhihu.com/collection/32063177
  python fetch.py 32063177 F:\\Obsidian\\我的知识库 --list-only
"""
import asyncio
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime
from playwright.async_api import async_playwright

sys.stdout.reconfigure(encoding='utf-8')

# ============================================================
# 配置
# ============================================================
WORKSPACE = os.environ.get('OPENCLAW_WORKSPACE',
                           os.path.join(os.path.expanduser('~'), '.openclaw', 'workspace'))
COOKIE_FILE = os.path.join(WORKSPACE, 'zhihu_cookies_real.json')
USER_DATA = os.path.join(WORKSPACE, 'chrome_user_data')

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    'Referer': 'https://www.zhihu.com/'
}

REQUIREMENTS = [
    'playwright>=1.40.0',
    'urllib3',
]


# ============================================================
# 工具函数
# ============================================================
def parse_collection_id(raw):
    """从 URL 或纯 ID 提取收藏夹 ID"""
    raw = raw.strip().strip('"\'')
    m = re.search(r'/collection/(\d+)', raw)
    if m:
        return m.group(1)
    if re.match(r'^\d+$', raw):
        return raw
    raise ValueError(f'无法解析收藏夹 ID: {raw}')


def slugify(text):
    text = re.sub(r'[^\w\s\u4e00-\u9fff-]', '', text)
    text = re.sub(r'[-\s]+', '-', text.strip())
    return text[:60] or 'untitled'


def ts_to_date(ts):
    ts = str(ts).strip()
    if not ts:
        return 'N/A'
    try:
        ts = ts[:10] if len(ts) > 10 else ts
        return datetime.fromtimestamp(int(ts)).strftime('%Y-%m-%d')
    except:
        return ts


def load_cookies():
    if not os.path.exists(COOKIE_FILE):
        raise FileNotFoundError(
            f'Cookie 文件不存在: {COOKIE_FILE}\n'
            '请先运行: python export_cookies.py\n'
            '或重新登录: python zhihu_login_save.py'
        )
    with open(COOKIE_FILE, 'r', encoding='utf-8') as f:
        d = json.load(f)
    return d.get('cookie_str', '')


def api_fetch(url, cookie_str):
    req = urllib.request.Request(url, headers={**HEADERS, 'Cookie': cookie_str})
    resp = urllib.request.urlopen(req, timeout=20)
    return json.loads(resp.read())


def download_img(url, answer_id, idx, img_dir):
    if not url or url.startswith('data:') or not url.startswith('http'):
        return url
    ext = os.path.splitext(url.split('?')[0].split('/')[-1])[1][:4]
    if not re.match(r'^\.[a-z]{2,4}$', ext):
        ext = '.jpg'
    img_name = f'zhihu_{answer_id}_img_{idx}{ext}'
    local_path = os.path.join(img_dir, img_name)
    if os.path.exists(local_path):
        return f'../.assets/images/{img_name}'
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        resp = urllib.request.urlopen(req, timeout=10)
        with open(local_path, 'wb') as f:
            f.write(resp.read())
        return f'../.assets/images/{img_name}'
    except Exception:
        return url


def html_to_md(html, answer_id, img_dir):
    img_idx = [0]

    def rep_img(m):
        url = m.group(1)
        new_url = download_img(url, answer_id, img_idx[0], img_dir)
        img_idx[0] += 1
        alt = str(img_idx[0])
        return '![' + alt + '](' + new_url + ')'

    html = re.sub(r'<br\s*/?>', '\n', html)
    html = re.sub(r'<p[^>]*>(.*?)</p>', r'\1\n\n', html, flags=re.DOTALL)
    html = re.sub(r'<img[^>]+src=["\']([^"\']+)["\']', rep_img, html)
    html = re.sub(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r'[\2](\1)', html)
    html = re.sub(r'<[^>]+>', '', html)
    html = re.sub(r'!\[!?\d+\]\([^)]+\)\]\(([^)]+)\)', r'![](\1)', html)
    html = re.sub(r'\n{3,}', '\n\n', html)
    return html.strip()


# ============================================================
# Step 1: 抓取收藏夹列表
# ============================================================
def fetch_list(collection_id):
    print(f'\n[*] 抓取收藏夹列表: https://www.zhihu.com/collection/{collection_id}')
    cookie_str = load_cookies()

    all_items = []
    offset = 0
    limit = 20
    page = 0

    while True:
        page += 1
        url = f'https://www.zhihu.com/api/v4/collections/{collection_id}/items?offset={offset}&limit={limit}'
        try:
            data = api_fetch(url, cookie_str)
            items = _parse_items(data)
            if not items:
                break
            all_items.extend(items)
            print(f'  Page {page}: +{len(items)} = {len(all_items)} 总计')
            if len(items) < limit:
                break
            offset += limit
            time.sleep(0.3)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise RuntimeError(
                    'Cookie 失效 (HTTP 401)。\n'
                    '请重新导出 cookie: python export_cookies.py\n'
                    '然后重试。'
                )
            raise RuntimeError(f'HTTP {e.code}: {e.read().decode(errors="replace")[:200]}')
        except Exception as e:
            raise RuntimeError(f'抓取列表失败: {e}')

    print(f'\n[*] 共 {len(all_items)} 条回答')
    return all_items


def _parse_items(data):
    items = []
    for item in data.get('data', []):
        content = item.get('content', {})
        answer = content.get('answer', {})
        question = content.get('question', {}) or answer.get('question', {})
        author = content.get('author', {}) or answer.get('author', {})
        answer_id = answer.get('id') or content.get('id')
        question_id = question.get('id')
        if not answer_id:
            continue
        items.append({
            'answer_id': str(answer_id),
            'question_id': str(question_id),
            'question_title': question.get('title', 'N/A'),
            'author_name': author.get('name', 'N/A'),
            'author_url': author.get('url', '').replace('api/v4/people/', ''),
            'voteup': content.get('voteup_count', 0) or answer.get('voteup_count', 0),
            'created': answer.get('created_time', '') or content.get('created_time', ''),
            'url': f'https://www.zhihu.com/question/{question_id}/answer/{answer_id}',
        })
    return items


# ============================================================
# Step 2: Playwright 批量下载 HTML
# ============================================================
async def fetch_html_batch(items, collection_id):
    raw_dir = os.path.join(WORKSPACE, f'coll_{collection_id}_raw')
    os.makedirs(raw_dir, exist_ok=True)

    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            USER_DATA, headless=True,
            args=['--disable-blink-features=AutomationControlled', '--no-sandbox'],
            user_agent=HEADERS['User-Agent']
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()

        cookies = await ctx.cookies('https://www.zhihu.com')
        if 'z_c0' not in [c['name'] for c in cookies]:
            print('[!] 未检测到登录态 (z_c0 缺失)，请先运行 export_cookies.py 导出 cookie')
            await ctx.close()
            return raw_dir, 0, len(items), 0

        success = skip = err = 0
        for i, item in enumerate(items):
            answer_id = item['answer_id']
            title = item['question_title']
            raw_file = os.path.join(raw_dir, f'{answer_id}.json')

            if os.path.exists(raw_file):
                skip += 1
                continue

            print(f'  [{i+1}/{len(items)}] {title[:35]}... ', end='', flush=True)
            try:
                await page.goto(item['url'], wait_until='domcontentloaded', timeout=30000)
                await asyncio.sleep(2)
                try:
                    await page.wait_for_selector('.RichContent-inner', timeout=8000)
                except:
                    pass

                content_html = await page.evaluate('''() => {
                    const el = document.querySelector('.RichContent-inner');
                    if (!el) return '';
                    const clone = el.cloneNode(true);
                    const actions = clone.querySelector('.ContentItem-actions');
                    if (actions) actions.remove();
                    return clone.innerHTML;
                }''')

                if content_html:
                    with open(raw_file, 'w', encoding='utf-8') as f:
                        json.dump({
                            'answer_id': answer_id,
                            'title': title,
                            'author': item['author_name'],
                            'voteup': item['voteup'],
                            'url': item['url'],
                            'content_html': content_html
                        }, f, ensure_ascii=False)
                    print('OK')
                    success += 1
                else:
                    print('EMPTY')
                    err += 1

                await asyncio.sleep(1.5)
            except Exception as e:
                print(f'ERR: {str(e)[:50]}')
                err += 1
                await asyncio.sleep(2)

        await ctx.close()

    print(f'\n[*] 下载: 成功 {success} | 跳过 {skip} | 失败 {err}')
    return raw_dir, success, len(items), err


# ============================================================
# Step 3: 处理并写入 Obsidian Vault
# ============================================================
def write_to_vault(items, raw_dir, collection_id, collection_name, collection_url, vault):
    os.makedirs(vault, exist_ok=True)
    img_dir = os.path.join(vault, '.assets', 'images')
    os.makedirs(img_dir, exist_ok=True)

    collect_time = datetime.now().strftime('%Y-%m-%d')
    written = 0

    for item in items:
        answer_id = item['answer_id']
        raw_file = os.path.join(raw_dir, f'{answer_id}.json')
        if not os.path.exists(raw_file):
            continue

        with open(raw_file, 'r', encoding='utf-8') as f:
            raw = json.load(f)

        html_content = raw.get('content_html', '')
        if not html_content:
            continue

        md_body = html_to_md(html_content, answer_id, img_dir)
        frontmatter = _build_frontmatter(item, collection_id, collection_name, collection_url, collect_time)

        author_slug = slugify(item['author_name'])
        filename = f'{answer_id}_{author_slug}.md'
        filepath = os.path.join(vault, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(frontmatter + md_body)

        written += 1

    md_count = len([f for f in os.listdir(vault) if f.endswith('.md')])
    img_count = len(os.listdir(img_dir)) if os.path.exists(img_dir) else 0
    print(f'\n[*] Obsidian 库写入完成')
    print(f'    Vault: {vault}')
    print(f'    .md: {md_count} (本次: {written})')
    print(f'    图片: {img_count}')
    return written, md_count, img_count


def _build_frontmatter(item, collection_id, collection_name, collection_url, collect_time):
    tags = ['知乎收藏', f'收藏夹:{collection_name}', f'作者:{item["author_name"]}']
    tags_str = ', '.join(f'"{t}"' for t in tags)
    author = item['author_name']
    qtitle = item['question_title']
    url = item['url']
    aid = item['answer_id']
    qid = item['question_id']
    vup = item['voteup']
    aurl = item['author_url']
    lines = [
        '---',
        f'title: "{qtitle}"',
        f'uid: zhihu-coll-{aid}',
        f'collection: "{collection_name}"',
        f'collection_id: {collection_id}',
        f'question_id: {qid}',
        f'answer_id: {aid}',
        f'author: "{author}"',
        f'author_url: "{aurl}"',
        f'source: "{collection_url}"',
        f'采集时间: {collect_time}',
        f'原始问题: "{qtitle}"',
        f'原始链接: {url}',
        f'赞同: {vup}',
        f'created: "{ts_to_date(item["created"])}"',
        f'tags: [{tags_str}]',
        '---',
        '',
        f'# {qtitle}',
        '',
        f'> 作者: [{author}]({aurl}) | 赞同: {vup} | [原文链接]({url})',
        ''
    ]
    return '\n'.join(lines)


# ============================================================
# 主入口
# ============================================================
async def main():
    argv = sys.argv[1:]

    if not argv or '--help' in argv or '-h' in argv:
        print(__doc__)
        return

    # 解析参数
    list_only = '--list-only' in argv
    if list_only:
        argv.remove('--list-only')

    if len(argv) < 1:
        print('错误: 缺少收藏夹 URL 或 ID')
        print(__doc__)
        sys.exit(1)

    raw = argv[0]
    vault = argv[1] if len(argv) > 1 else None

    # 解析收藏夹 ID
    try:
        collection_id = parse_collection_id(raw)
    except ValueError as e:
        print(f'错误: {e}')
        sys.exit(1)

    # 默认 Vault 路径
    if not vault:
        vault = r'F:\WorkBuddy\知乎收藏夹'

    collection_name = f'收藏夹_{collection_id}'
    collection_url = f'https://www.zhihu.com/collection/{collection_id}'

    print(f'[*] 收藏夹 ID: {collection_id}')
    print(f'[*] Vault: {vault}')

    # Step 1: 列表
    try:
        items = fetch_list(collection_id)
    except (FileNotFoundError, RuntimeError) as e:
        print(f'[!] {e}')
        sys.exit(1)

    if list_only:
        # 只保存列表
        list_file = os.path.join(vault, f'收藏夹_{collection_id}_列表.json')
        os.makedirs(vault, exist_ok=True)
        with open(list_file, 'w', encoding='utf-8') as f:
            json.dump({
                'collection_id': collection_id,
                'collection_name': collection_name,
                'collection_url': collection_url,
                'collect_time': datetime.now().strftime('%Y-%m-%d'),
                'total': len(items),
                'items': items
            }, f, ensure_ascii=False, indent=2)
        print(f'\n[*] 列表已保存: {list_file}')
        return

    # Step 2: 批量下载
    print(f'\n[*] 启动 Playwright 批量下载 ({len(items)} 条)...')
    raw_dir, success, total, err = await fetch_html_batch(items, collection_id)

    if success == 0 and err > 0:
        print('[!] 下载全部失败，请检查登录态')
        sys.exit(1)

    # Step 3: 写入 Vault
    write_to_vault(items, raw_dir, collection_id, collection_name, collection_url, vault)


if __name__ == '__main__':
    if '--list-only' not in sys.argv:
        asyncio.run(main())
    else:
        asyncio.run(main())
