import asyncio
import csv
import os
from datetime import timezone
from twikit import Client
from twikit.utils import build_query


# 検索条件（2025-08 全体、語句は OR 条件）
KEYWORDS = [
    'アオハル祭',
    '渋谷アオハル',
]
# 8月全体を対象にするため、until は9/1(排他的)に設定
SINCE = '2025-08-01'
UNTIL = '2025-09-01'
OUTPUT = 'tweets_2025-08.csv'


# 認証: すでに cookies.json がある場合は load_cookies を推奨
# 無い場合は下の login を使用
AUTH_INFO_1 = '...'
AUTH_INFO_2 = '...'
PASSWORD = '...'


async def main():
    client = Client('ja-JP')
    # 認証: cookies.json があればそれを使用。無ければ資格情報でログイン。
    cookies_path_candidates = [
        'cookies.json',
        os.path.join(os.path.dirname(__file__), 'cookies.json'),
        os.path.join(os.getcwd(), 'cookies.json'),
    ]
    cookies_path = next((p for p in cookies_path_candidates if os.path.exists(p)), None)
    if cookies_path is not None:
        client.load_cookies(cookies_path)
    else:
        # 環境変数から安全に取得（設定が無ければファイル先頭の定数を利用）
        auth_info_1 = os.getenv('TWIKIT_AUTH_INFO_1', AUTH_INFO_1)
        auth_info_2 = os.getenv('TWIKIT_AUTH_INFO_2', AUTH_INFO_2)
        password = os.getenv('TWIKIT_PASSWORD', PASSWORD)
        totp_secret = os.getenv('TWIKIT_TOTP_SECRET')

        if auth_info_1 == '...' or password == '...':
            print('認証情報が未設定のため中断しました。cookies.json を配置するか、環境変数 TWIKIT_AUTH_INFO_1 / TWIKIT_PASSWORD（任意で TWIKIT_AUTH_INFO_2, TWIKIT_TOTP_SECRET）を設定してください。')
            return

        # ログイン後に cookies.json へ保存できるよう cookies_file を指定
        await client.login(
            auth_info_1=auth_info_1,
            auth_info_2=None if auth_info_2 == '...' else auth_info_2,
            password=password,
            totp_secret=totp_secret,
            cookies_file='cookies.json'
        )

    # OR 条件: or_keywords にフレーズ（ダブルクオート付）を渡して少なくとも1つ含むツイートを検索
    query = build_query(
        text='',
        options={
            'or_keywords': [f'"{kw}"' for kw in KEYWORDS],
            'since': SINCE,
            'until': UNTIL,
        }
    )

    # 時系列重視で取得
    tweets = await client.search_tweet(query, 'Latest', count=20)

    with open(OUTPUT, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                'tweet_id', 'date_utc', 'time_utc', 'text', 'media_urls',
                'like_count', 'retweet_count', 'reply_count', 'quote_count', 'view_count',
                'user_id', 'screen_name', 'followers_count', 'user_description', 'user_name'
            ],
        )
        writer.writeheader()

        seen_ids = set()
        while len(tweets) > 0:
            for tweet in tweets:
                if tweet.id in seen_ids:
                    continue
                seen_ids.add(tweet.id)
                u = tweet.user
                # UTCの年月日・時刻に分割
                dt_utc = tweet.created_at_datetime.astimezone(timezone.utc)
                date_utc = dt_utc.strftime('%Y-%m-%d')
                time_utc = dt_utc.strftime('%H:%M:%S')

                # メディアURL（画像は media_url、動画/GIF は最高ビットレートのストリームURL）
                media_urls = []
                try:
                    for m in (tweet.media or []):
                        media_type = getattr(m, 'type', None)
                        if media_type == 'photo':
                            if getattr(m, 'media_url', None):
                                media_urls.append(m.media_url)
                        else:
                            # video / animated_gif
                            streams = getattr(m, 'streams', []) or []
                            if streams:
                                best = max(streams, key=lambda s: (getattr(s, 'bitrate', 0) or 0))
                                if getattr(best, 'url', None):
                                    media_urls.append(best.url)
                            elif getattr(m, 'media_url', None):
                                media_urls.append(m.media_url)
                except Exception:
                    pass
                media_urls_str = ' '.join(media_urls)

                writer.writerow({
                    'tweet_id': tweet.id,
                    'date_utc': date_utc,
                    'time_utc': time_utc,
                    'text': tweet.full_text,
                    'media_urls': media_urls_str,
                    'like_count': tweet.favorite_count,
                    'retweet_count': tweet.retweet_count,
                    'reply_count': tweet.reply_count,
                    'quote_count': tweet.quote_count,
                    'view_count': tweet.view_count,
                    'user_id': u.id,
                    'screen_name': u.screen_name,
                    'followers_count': u.followers_count,
                    'user_description': u.description,
                    'user_name': u.name,
                })
            tweets = await tweets.next()

    print(f'CSV に保存しました: {OUTPUT}')


if __name__ == '__main__':
    asyncio.run(main())


