# worker.py (Pre-Arrival Notification Final Version)

import os
import asyncio
from datetime import datetime, timedelta
from linebot.v3.messaging import Configuration, ApiClient, MessagingApi, PushMessageRequest, TextMessage
from flight_scraper import get_raw_flight_data

# --- 設定 ---
CHANNEL_ACCESS_TOKEN = os.environ.get('CHANNEL_ACCESS_TOKEN')
CHANNEL_SECRET = os.environ.get('CHANNEL_SECRET')
NOTIFIED_FLIGHTS_FILE = 'notified_flights.txt'
SUBSCRIBERS_FILE = 'subscribers.txt'
# ---

def get_notified_flights():
    """讀取已經通知過的航班紀錄"""
    if not os.path.exists(NOTIFIED_FLIGHTS_FILE): return set()
    with open(NOTIFIED_FLIGHTS_FILE, 'r') as f:
        return set(line.strip() for line in f)

def add_notified_flight(flight_id):
    """將新的航班編號加入紀錄"""
    with open(NOTIFIED_FLIGHTS_FILE, 'a') as f:
        f.write(flight_id + '\n')

def get_subscribers():
    """讀取所有訂閱者的 User ID"""
    if not os.path.exists(SUBSCRIBERS_FILE): return []
    with open(SUBSCRIBERS_FILE, 'r') as f:
        return [line.strip() for line in f]

async def main():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 開始執行抵達前提醒任務...")
    
    all_flights = await get_raw_flight_data()
    if not all_flights:
        print("抓取不到任何航班資料，任務結束。")
        return

    notified_flights = get_notified_flights()
    now = datetime.now()
    
    new_flights_to_notify = []
    for flight in all_flights:
        flight_id = f"{flight['flight_code']}-{flight['sched_arr']}"
        
        # 如果已經通知過，就跳過
        if flight_id in notified_flights:
            continue

        # --- 全新的時間判斷邏輯 ---
        try:
            # 將航班的「表定到達時間」轉換為時間物件
            flight_arrival_time = datetime.strptime(f"{now.year}-{now.month}-{now.day} {flight['sched_arr']}", "%Y-%m-%d %H:%M")
            
            # 計算距離現在還有多久抵達
            time_until_arrival = flight_arrival_time - now
            
            # 判斷是否落在「0 到 30 分鐘」這個區間內
            if timedelta(minutes=0) < time_until_arrival <= timedelta(minutes=30):
                new_flights_to_notify.append(flight)
                add_notified_flight(flight_id) # 加入通知紀錄，避免重複通知
        except ValueError:
            # 如果時間格式錯誤，就忽略這筆資料
            continue
    # --- 邏輯結束 ---

    if not new_flights_to_notify:
        print("沒有即將在30分鐘內抵達的新航班需要通知，任務結束。")
        return

    subscribers = get_subscribers()
    if not subscribers:
        print("沒有任何訂閱者，任務結束。")
        return
        
    print(f"發現 {len(new_flights_to_notify)} 筆即將抵達的航班，準備推播給 {len(subscribers)} 位訂閱者...")
    configuration = Configuration(access_token=CHANNEL_ACCESS_TOKEN)
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        for flight in new_flights_to_notify:
            # 計算剩餘時間（分鐘）
            arrival_time = datetime.strptime(f"{now.year}-{now.month}-{now.day} {flight['sched_arr']}", "%Y-%m-%d %H:%M")
            remaining_minutes = int((arrival_time - now).total_seconds() / 60)

            message_text = (
                f"✈️ 航班即將抵達提醒\n"
                f"--------------------\n"
                f"班次: {flight['flight_code']} ({flight['airline']})\n"
                f"來自: {flight['origin']}\n"
                f"預計約 {remaining_minutes} 分鐘後抵達 (表定 {flight['sched_arr']})\n"
                f"狀態: {flight['remark']}"
            )
            for user_id in subscribers:
                line_bot_api.push_message(PushMessageRequest(to=user_id, messages=[TextMessage(text=message_text)]))
    print("推播完成，任務結束。")

if __name__ == "__main__":
    if not CHANNEL_ACCESS_TOKEN or not CHANNEL_SECRET:
        raise ValueError("錯誤：CHANNEL_ACCESS_TOKEN 或 CHANNEL_SECRET 環境變數未設定。")
    asyncio.run(main())