# app.py (部署最終版)

import os
import asyncio
from flask import Flask, request, abort
from datetime import datetime
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import Configuration, ApiClient, MessagingApi, ReplyMessageRequest, TextMessage
from linebot.v3.webhooks import MessageEvent, TextMessageContent
from flight_scraper import get_raw_flight_data, format_flights_for_display

app = Flask(__name__)

# --- 從 Render 的環境變數中讀取金鑰 ---
CHANNEL_ACCESS_TOKEN = os.environ.get('CHANNEL_ACCESS_TOKEN')
CHANNEL_SECRET = os.environ.get('CHANNEL_SECRET')
# ---
SUBSCRIBERS_FILE = 'subscribers.txt'

if not CHANNEL_SECRET or not CHANNEL_ACCESS_TOKEN:
    raise ValueError("錯誤：CHANNEL_ACCESS_TOKEN 或 CHANNEL_SECRET 環境變數未設定。")

handler = WebhookHandler(CHANNEL_SECRET)
configuration = Configuration(access_token=CHANNEL_ACCESS_TOKEN)

# ... (剩下的 callback 和 handle_message 函式與您之前的版本完全相同，此處省略以求簡潔) ...
@app.route("/callback", methods=['POST'])
def callback():
    signature = request.headers['X-Line-Signature']
    body = request.get_data(as_text=True)
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    return 'OK'

@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event):
    user_message = event.message.text.strip().lower()
    user_id = event.source.user_id
    filters = {'1': {}, '2': {'filter_by_status': '延誤'}, '3': {'filter_by_origin': '臺北'},
               '4': {'filter_by_origin': '臺中'}, '5': {'filter_by_origin': '高雄'}}
    if user_message in filters:
        all_flights = asyncio.run(get_raw_flight_data())
        reply_text = format_flights_for_display(all_flights, datetime.now(), **filters[user_message])
        reply_messages = [TextMessage(text=reply_text)]
    elif user_message in ['subscribe', '訂閱']:
        with open(SUBSCRIBERS_FILE, 'a+') as f:
            f.seek(0)
            subscribers = {line.strip() for line in f}
            if user_id in subscribers:
                reply_text = "您已經訂閱過航班通知了喔！"
            else:
                f.write(user_id + '\n')
                reply_text = "✅ 成功訂閱航班通知！有新的航班狀態時，我會主動通知您。"
        reply_messages = [TextMessage(text=reply_text)]
    elif user_message in ['unsubscribe', '取消訂閱']:
        try:
            with open(SUBSCRIBERS_FILE, 'r') as f:
                subscribers = [line.strip() for line in f if line.strip() != user_id]
            with open(SUBSCRIBERS_FILE, 'w') as f:
                for sub in subscribers:
                    f.write(sub + '\n')
            reply_text = "您已取消訂閱航班通知。"
        except FileNotFoundError:
            reply_text = "目前無人訂閱，無需取消。"
        reply_messages = [TextMessage(text=reply_text)]
    else:
        default_reply = ("您好！👋 這裡是澎湖機場入境航班查詢機器人。\n\n"
                         "【手動查詢】請輸入數字指令：\n"
                         "1. 查一小時內所有航班\n2. 查一小時內延誤航班\n"
                         "3. 查一小時內臺北抵達航班\n4. 查一小時內臺中抵達航班\n"
                         "5. 查一小時內高雄抵達航班\n\n"
                         "【自動通知】\n輸入「訂閱」：我會在航班抵達前約30分鐘主動通知您。\n"
                         "輸入「取消訂閱」：停止接收通知。")
        reply_messages = [TextMessage(text=default_reply)]
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_bot_api.reply_message(ReplyMessageRequest(reply_token=event.reply_token, messages=reply_messages))