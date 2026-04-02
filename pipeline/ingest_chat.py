"""카카오톡 CSV 수집 — CSV 파일을 파싱하여 DB에 저장한다.

Usage:
    python3 ingest_chat.py /path/to/KakaoTalk_Chat_xxx.csv
"""

import csv
import os
import re
import sys
from datetime import datetime

from config import BOT_USERS, is_system_message
from db import get_connection, init_db


def parse_chat_name(file_path: str) -> str:
    """파일명에서 채팅방 이름을 추출한다.

    KakaoTalk_Chat_[채팅방이름]_날짜.csv → 채팅방이름
    """
    basename = os.path.basename(file_path)
    match = re.search(r"KakaoTalk_Chat_\[(.+?)\]", basename)
    return match.group(1) if match else basename


def ingest(csv_path: str):
    """CSV 파일을 파싱하여 DB에 저장한다."""
    if not os.path.exists(csv_path):
        print(f"File not found: {csv_path}")
        sys.exit(1)

    conn = get_connection()
    chat_name = parse_chat_name(csv_path)
    file_name = os.path.basename(csv_path)

    # 이미 임포트된 파일인지 확인
    existing = conn.execute(
        "SELECT id, message_count FROM chat_sources WHERE file_name = ?", (file_name,)
    ).fetchone()
    if existing:
        print(f"Already imported: {file_name} ({existing['message_count']} messages)")
        print("Re-importing: dropping old data...")
        conn.execute("DELETE FROM messages WHERE source_id = ?", (existing["id"],))
        conn.execute("DELETE FROM chat_sources WHERE id = ?", (existing["id"],))
        conn.commit()

    # chat_sources 등록
    cur = conn.execute(
        "INSERT INTO chat_sources (file_name, chat_name) VALUES (?, ?)",
        (file_name, chat_name),
    )
    source_id = cur.lastrowid

    # CSV 파싱
    total = 0
    skipped_bot = 0
    skipped_system = 0
    user_cache: dict[str, int] = {}  # display_name → user_id

    with open(csv_path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            user_name = row.get("User", "").strip()
            message = row.get("Message", "").strip()
            date_str = row.get("Date", "").strip()

            if not user_name or not message:
                continue

            # 봇 메시지 스킵
            if user_name in BOT_USERS:
                skipped_bot += 1
                continue

            # 시스템 메시지 판별
            system = is_system_message(user_name, message)
            if system:
                skipped_system += 1
                continue

            # 유저 조회/생성
            if user_name not in user_cache:
                user_row = conn.execute(
                    "SELECT id FROM users WHERE display_name = ?", (user_name,)
                ).fetchone()
                if user_row:
                    user_cache[user_name] = user_row["id"]
                else:
                    cur = conn.execute(
                        "INSERT INTO users (display_name, first_seen, last_seen) VALUES (?, ?, ?)",
                        (user_name, date_str, date_str),
                    )
                    user_cache[user_name] = cur.lastrowid

            user_id = user_cache[user_name]

            conn.execute(
                "INSERT INTO messages (source_id, user_id, content, sent_at, is_system) VALUES (?, ?, ?, ?, 0)",
                (source_id, user_id, message, date_str),
            )
            total += 1

            if total % 10000 == 0:
                conn.commit()
                print(f"  ... {total} messages ingested")

    conn.commit()

    # 유저별 통계 업데이트
    conn.execute("""
        UPDATE users SET
            message_count = (SELECT COUNT(*) FROM messages WHERE user_id = users.id AND is_system = 0),
            first_seen = (SELECT MIN(sent_at) FROM messages WHERE user_id = users.id),
            last_seen = (SELECT MAX(sent_at) FROM messages WHERE user_id = users.id)
    """)

    # chat_sources 메시지 수 업데이트
    conn.execute(
        "UPDATE chat_sources SET message_count = ? WHERE id = ?",
        (total, source_id),
    )
    conn.commit()
    conn.close()

    print(f"\nDone: {file_name}")
    print(f"  Chat: {chat_name}")
    print(f"  Messages: {total}")
    print(f"  Users: {len(user_cache)}")
    print(f"  Skipped: bot={skipped_bot}, system={skipped_system}")


def main():
    init_db()

    if len(sys.argv) < 2:
        print("Usage: python3 ingest_chat.py /path/to/KakaoTalk_Chat_xxx.csv")
        sys.exit(1)

    ingest(sys.argv[1])


if __name__ == "__main__":
    main()
