import asyncio
import httpx
import json
import re
from typing import Optional

async def fetch_fund_tiantian(code: str) -> Optional[dict]:
    """从天天基金获取基金数据"""
    url = f"https://fundgz.1234567.com.cn/js/{code}.js"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return None
            text = resp.content.decode('utf-8')
            match = re.search(r"jsonpgz\((.*)\);", text)
            if not match:
                return None
            data = json.loads(match.group(1))
            # gszzl = 估算涨跌幅（字符串，如 "1.15" 或 "-0.50"）
            gszzl_raw = data.get("gszzl")
            estimate_change = None
            if gszzl_raw is not None:
                try:
                    estimate_change = float(gszzl_raw)
                except (ValueError, TypeError):
                    pass
            return {
                "code": data.get("fundcode"),
                "name": data.get("name"),
                "nav": float(data.get("dwjz", 0)) or None,
                "nav_date": data.get("jzrq"),
                "estimate_nav": float(data.get("gsz", 0)) or None,
                "estimate_change": estimate_change,
                "estimate_time": data.get("gztime"),
            }
    except Exception:
        return None

async def fetch_fund_eastmoney(code: str) -> Optional[dict]:
    """从东方财富获取基金数据（备用源）"""
    url = (
        "https://fundmobapi.eastmoney.com/FundMNewApi/FundMNFInfo"
        "?pageIndex=1&pageSize=1&appType=ttjj&product=EFund&plat=Android"
        f"&Version=1&deviceid=123&deviceModel=123&productLine=MM&codes={code}"
    )
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return None
            data = resp.json()
            items = data.get("Datas", [])
            if not items:
                return None
            item = items[0]
            # 尝试提取涨跌幅（不同接口字段名可能不同）
            estimate_change = None
            for key in ["GSZZL", "NAVCHG", "RZDF"]:
                if key in item:
                    try:
                        estimate_change = float(item[key])
                        break
                    except (ValueError, TypeError):
                        pass
            # 尝试从 GZTIME 提取净值日期（格式通常为 "2026-04-27 15:00"）
            nav_date = None
            gztime = item.get("GZTIME")
            if gztime and " " in gztime:
                nav_date = gztime.split(" ")[0]
            return {
                "code": item.get("FCODE"),
                "name": item.get("SHORTNAME"),
                "nav": float(item.get("NAV", 0)) or None,
                "nav_date": nav_date,
                "estimate_nav": float(item.get("GSZ", 0)) or None,
                "estimate_change": estimate_change,
                "estimate_time": gztime,
            }
    except Exception:
        return None

async def fetch_fund_data(code: str) -> Optional[dict]:
    """获取基金数据，带 fallback。优先返回有 nav 的源，否则返回有 estimate_nav 的，最后才返回任意可用响应。"""
    tt = await fetch_fund_tiantian(code)
    if tt and tt.get("nav"):
        return tt
    em = await fetch_fund_eastmoney(code)
    if em and em.get("nav"):
        return em
    if tt and tt.get("estimate_nav"):
        return tt
    if em and em.get("estimate_nav"):
        return em
    return tt or em

async def search_funds(keyword: str) -> list:
    """从东方财富搜索基金"""
    url = (
        "https://searchapi.eastmoney.com/api/suggest/get"
        "?input=%s&type=14&count=20&market=txfund"
    ) % keyword
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url)
            data = json.loads(resp.content.decode('utf-8'))
            items = data.get("QuotationCodeTable", {}).get("Data", [])
            return [{"code": i.get("Code"), "name": i.get("Name")} for i in items]
    except Exception:
        return []

async def _fetch_history_page(client, code: str, page: int, per_page: int) -> list:
    """抓取单页历史净值"""
    url = f"https://fundf10.eastmoney.com/F10DataApi.aspx?type=lsjz&code={code}&page={page}&per={per_page}"
    try:
        resp = await client.get(url)
        if resp.status_code != 200:
            return []
        text = resp.text
        m = re.search(r'content:"(.*?)",', text, re.DOTALL)
        if not m:
            return []
        html = m.group(1).replace('\\"', '"').replace('\\/', '/')
        rows = re.findall(r'<tr>(.*?)</tr>', html, re.DOTALL)
        page_result = []
        for row in rows:
            tds = re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL)
            if len(tds) >= 2:
                date_str = re.sub(r'<[^>]+>', '', tds[0]).strip()
                nav_str = re.sub(r'<[^>]+>', '', tds[1]).strip()
                try:
                    page_result.append({"date": date_str, "nav": float(nav_str)})
                except ValueError:
                    continue
        return page_result
    except Exception:
        return []


async def fetch_fund_history(code: str, days: int = 30) -> list:
    """从东方财富获取基金历史净值（支持分页并发）"""
    per_page = 20
    pages = (days + per_page - 1) // per_page
    all_result = []
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            tasks = [_fetch_history_page(client, code, p, per_page) for p in range(1, pages + 1)]
            results = await asyncio.gather(*tasks)
            for page_result in results:
                all_result.extend(page_result)
                if len(page_result) < per_page:
                    break
        return all_result[:days]
    except Exception:
        return []
