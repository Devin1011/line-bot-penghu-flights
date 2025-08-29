# flight_scraper.py

import asyncio
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from playwright.async_api import async_playwright
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def _parse_arrival_table(soup):
    """
    解析 HTML 表格，並回傳一個包含所有航班資訊的「字典列表」。
    """
    table = soup.select_one("table.table-one-line")
    if not table: return []

    rows = table.find_all('tr')[1:]
    if not rows: return []

    all_flights = []
    for row in rows:
        cells = row.find_all('td')
        if len(cells) < 9: continue
        
        flight_data = {
            "airline": cells[0].get_text(strip=True),
            "flight_code": cells[1].get_text(strip=True),
            "origin": cells[2].get_text(strip=True),
            "sched_dep": cells[4].get_text(strip=True),
            "actual_dep": cells[5].get_text(strip=True),
            "sched_arr": cells[6].get_text(strip=True),
            "actual_arr": cells[7].get_text(strip=True),
            "remark": cells[8].get_text(strip=True),
        }
        all_flights.append(flight_data)
        
    return all_flights

async def get_raw_flight_data():
    """
    [核心功能1]：抓取網頁並回傳原始的、未經過濾的航班資料列表。
    這個函式會被 app.py 和 worker.py 同時使用。
    """
    try:
        arrival_url = "https://www.mkport.gov.tw/Flight/moreArrival.aspx?1=1&MenuID=5F8C5942FDC5D1C4"
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            await page.goto(arrival_url, timeout=20000)
            await page.wait_for_selector("table.table-one-line", timeout=10000)
            html_content = await page.content()
            await browser.close()
        
        soup = BeautifulSoup(html_content, 'html.parser')
        return _parse_arrival_table(soup)
    except Exception as e:
        print(f"Playwright 抓取時發生錯誤: {e}")
        return []

def format_flights_for_display(flights, now, filter_by_status=None, filter_by_origin=None):
    """
    [核心功能2]：接收一個航班列表，並根據傳入的條件進行過濾，最後格式化為給使用者看的文字。
    """
    start_window = now
    end_window = now + timedelta(hours=1)
    
    filtered_flights = []
    for flight in flights:
        time_str_to_check = flight["sched_arr"]
        try:
            flight_datetime = datetime.strptime(f"{now.year}-{now.month}-{now.day} {time_str_to_check}", "%Y-%m-%d %H:%M")
            if not (start_window <= flight_datetime <= end_window): continue
            if filter_by_status and filter_by_status not in flight["remark"]: continue
            if filter_by_origin and filter_by_origin not in flight["origin"]: continue
            filtered_flights.append(flight)
        except ValueError:
            continue

    if not filtered_flights:
        return f"一小時內 ({start_window.strftime('%H:%M')}~{end_window.strftime('%H:%M')}) 無符合條件的入境航班。\n"

    title = f"🛬【澎湖即時入境航班 (查詢時間 {now.strftime('%H:%M')})】\n====================\n"
    formatted_text = ""
    for flight in filtered_flights:
        formatted_text += f"航空公司: {flight['airline']}\n來自: {flight['origin']}\n"
        formatted_text += f"表定起飛: {flight['sched_dep']}\n實際起飛: {flight['actual_dep']}\n"
        formatted_text += f"表定到達: {flight['sched_arr']}\n預估/實際到達: {flight['actual_arr']}\n"
        formatted_text += f"備註: {flight['remark']}\n--------------------\n"
        
    return title + formatted_text.strip()

async def main_test():
    """僅用於直接執行此檔案時的測試函式"""
    print("正在測試抓取航班資訊(最終功能拆分版)...")
    raw_data = await get_raw_flight_data()
    print("\n--- [測試] 手動查詢：一小時內所有來自「臺北」的航班 ---")
    formatted_result = format_flights_for_display(raw_data, datetime.now(), filter_by_origin="臺北")
    print(formatted_result)
    print("\n--- 測試結束 ---")

if __name__ == '__main__':
    asyncio.run(main_test())