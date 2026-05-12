"""
从 Playwright persistent context 导出真实 z_c0 cookie。

用法:
  python export_cookies.py

将真实 cookie (cookie_str 格式) 保存到 zhihu_cookies_real.json。
fetch.py 依赖此文件中的 cookie_str 进行 API 调用。
定期重新运行以保持 cookie 新鲜（建议每周一次）。
"""
import asyncio
import json
import os
import sys
sys.stdout.reconfigure(encoding='utf-8')
from datetime import datetime
from playwright.async_api import async_playwright

WORKSPACE = os.environ.get('OPENCLAW_WORKSPACE',
                           os.path.join(os.path.expanduser('~'), '.openclaw', 'workspace'))
COOKIE_FILE = os.path.join(WORKSPACE, 'zhihu_cookies_real.json')
USER_DATA = os.path.join(WORKSPACE, 'chrome_user_data')


async def main():
    print(f'[*] Workspace: {WORKSPACE}')
    print(f'[*] Cookie 输出: {COOKIE_FILE}')
    print(f'[*] 浏览器 Profile: {USER_DATA}')

    if not os.path.exists(USER_DATA):
        print('[!] 浏览器 Profile 不存在，请先运行 zhihu_login_save.py')
        sys.exit(1)

    print('[*] 启动浏览器...')
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            USER_DATA, headless=True,
            args=['--disable-blink-features=AutomationControlled', '--no-sandbox'],
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()

        print('[*] 访问知乎首页，同步 cookie...')
        await page.goto('https://www.zhihu.com/', wait_until='domcontentloaded', timeout=15000)
        await asyncio.sleep(3)

        cookies = await ctx.cookies('https://www.zhihu.com')
        print(f'[*] 共 {len(cookies)} 个 cookie')

        z_c0 = next((c['value'] for c in cookies if c['name'] == 'z_c0'), None)
        if not z_c0:
            print('[!] 未找到 z_c0，登录可能已过期')
            print('[*] 可用 cookies:', [c['name'] for c in cookies])
            await ctx.close()
            sys.exit(1)

        print(f'[*] z_c0 已找到: {z_c0[:30]}...')

        # 保存
        cookie_str = '; '.join(f"{c['name']}={c['value']}" for c in cookies)
        result = {
            'cookies': cookies,
            'cookie_str': cookie_str,
            'z_c0': z_c0,
            'exported_at': datetime.now().isoformat(),
            'note': '由 zhihu-collection-fetcher/export_cookies.py 导出，用于 API 调用'
        }
        os.makedirs(os.path.dirname(COOKIE_FILE), exist_ok=True)
        with open(COOKIE_FILE, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        print(f'[*] 已保存 {len(cookies)} 个 cookie 到:')
        print(f'    {COOKIE_FILE}')
        print(f'[*] 建议每周重新运行一次以保持 cookie 新鲜')

        await ctx.close()


if __name__ == '__main__':
    asyncio.run(main())
