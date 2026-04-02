"""페르소나 재료 추출 — 수집된 카카오톡 데이터를 정리하여 stdout으로 출력한다.

실제 페르소나 마크다운 생성은 Claude Code가 담당.
이 스크립트는 원본 데이터를 분석하기 좋은 형태로 정리만 한다.

Usage:
    python3 build_persona.py {display_name}       # 특정 유저 데이터 덤프
    python3 build_persona.py --top N              # 메시지 수 상위 N명 목록
    python3 build_persona.py --status             # 전체 현황
"""

import sys
from collections import defaultdict
from datetime import datetime

from config import PERSONAS_DIR, TOP_N
from db import get_connection, init_db


def _week_label(date_str: str) -> str:
    """날짜 문자열 → '2026-W01' 형태의 주차 라벨."""
    try:
        dt = datetime.fromisoformat(date_str)
        return f"{dt.year}-W{dt.isocalendar()[1]:02d}"
    except Exception:
        return "unknown"


def _month_label(date_str: str) -> str:
    """날짜 문자열 → '2026-01' 형태의 월 라벨."""
    try:
        dt = datetime.fromisoformat(date_str)
        return f"{dt.year}-{dt.month:02d}"
    except Exception:
        return "unknown"


def _sample_per_period(rows, date_col: str, max_per_period: int = 30) -> list:
    """월별로 균등 샘플링. 각 월에서 최대 max_per_period건."""
    periods = defaultdict(list)
    for r in rows:
        d = dict(r)
        label = _month_label(d.get(date_col) or "")
        periods[label].append(d)

    sampled = []
    for period in sorted(periods.keys()):
        items = periods[period]
        step = max(1, len(items) // max_per_period)
        sampled.extend(items[::step][:max_per_period])
    return sampled


def dump_user_data(display_name: str):
    """특정 유저의 채팅 데이터를 정리하여 출력한다."""
    conn = get_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE display_name = ?", (display_name,)
    ).fetchone()

    if not user:
        print(f"Unknown user: {display_name}")
        conn.close()
        return

    user_id = user["id"]
    total = user["message_count"]

    if total == 0:
        print(f"  {display_name}: 메시지 없음")
        conn.close()
        return

    # 메시지 로드 (시간순)
    messages = conn.execute(
        """SELECT content, sent_at FROM messages
           WHERE user_id = ? AND is_system = 0
           ORDER BY sent_at""",
        (user_id,),
    ).fetchall()

    # 월별 활동량
    monthly = conn.execute(
        """SELECT substr(sent_at, 1, 7) as month, COUNT(*) as cnt
           FROM messages WHERE user_id = ? AND is_system = 0
           GROUP BY month ORDER BY month""",
        (user_id,),
    ).fetchall()

    # 시간대별 활동량
    hourly = conn.execute(
        """SELECT CAST(substr(sent_at, 12, 2) AS INTEGER) as hour, COUNT(*) as cnt
           FROM messages WHERE user_id = ? AND is_system = 0
           GROUP BY hour ORDER BY hour""",
        (user_id,),
    ).fetchall()

    # 채팅방 정보
    sources = conn.execute(
        """SELECT cs.chat_name, COUNT(*) as cnt
           FROM messages m JOIN chat_sources cs ON m.source_id = cs.id
           WHERE m.user_id = ? AND m.is_system = 0
           GROUP BY cs.chat_name""",
        (user_id,),
    ).fetchall()

    conn.close()

    # 신뢰도
    if total >= 200:
        confidence = "높음"
    elif total >= 50:
        confidence = "중간"
    else:
        confidence = "낮음"

    # 출력
    print(f"# {display_name} 채팅 데이터")
    print(f"- 총 메시지: {total}건 | 신뢰도: {confidence}")
    print(f"- 활동 기간: {user['first_seen'][:10]} ~ {user['last_seen'][:10]}")
    for src in sources:
        print(f"- 채팅방: {dict(src)['chat_name']} ({dict(src)['cnt']}건)")
    print()

    if monthly:
        print("## 월별 활동량")
        for row in monthly:
            d = dict(row)
            print(f"  - {d['month']}: {d['cnt']}건")
        print()

    if hourly:
        print("## 시간대별 활동량")
        for row in hourly:
            d = dict(row)
            print(f"  - {d['hour']}시: {d['cnt']}건")
        print()

    # 메시지: 월별 균등 샘플링
    sampled = _sample_per_period(messages, "sent_at", 40)
    if sampled:
        print(f"## 채팅 메시지 (월별 샘플 {len(sampled)}건 / 전체 {total}건)")
        for d in sampled:
            date = (d.get("sent_at") or "")[:16]
            content = (d.get("content") or "").replace("\n", " ")[:500]
            print(f"\n[{date}] {content}")
        print()


def print_top(n: int = 30):
    """메시지 수 상위 N명을 출력한다."""
    conn = get_connection()
    rows = conn.execute(
        """SELECT display_name, message_count, first_seen, last_seen, persona_updated_at
           FROM users WHERE message_count > 0
           ORDER BY message_count DESC LIMIT ?""",
        (n,),
    ).fetchall()
    conn.close()

    print(f"{'#':<4} {'닉네임':<30} {'메시지':>8} {'활동기간':>25} {'페르소나':>12}")
    print("-" * 85)
    for i, row in enumerate(rows, 1):
        d = dict(row)
        period = f"{(d['first_seen'] or '')[:10]} ~ {(d['last_seen'] or '')[:10]}"
        persona = (d["persona_updated_at"] or "")[:10] or "없음"
        print(f"{i:<4} {d['display_name']:<30} {d['message_count']:>8} {period:>25} {persona:>12}")


def get_top_users(n: int = 20) -> list[str]:
    """메시지 수 상위 N명의 display_name 목록을 반환한다."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT display_name FROM users WHERE message_count > 0 ORDER BY message_count DESC LIMIT ?",
        (n,),
    ).fetchall()
    conn.close()
    return [row["display_name"] for row in rows]


def print_status():
    """전체 현황을 출력한다."""
    conn = get_connection()

    total_users = conn.execute("SELECT COUNT(*) as c FROM users WHERE message_count > 0").fetchone()["c"]
    total_messages = conn.execute("SELECT COUNT(*) as c FROM messages WHERE is_system = 0").fetchone()["c"]
    sources = conn.execute("SELECT file_name, chat_name, message_count, imported_at FROM chat_sources").fetchall()
    personas = conn.execute("SELECT COUNT(*) as c FROM users WHERE persona_updated_at IS NOT NULL").fetchone()["c"]

    conn.close()

    print("## 데이터 현황")
    print(f"- 총 유저: {total_users}명")
    print(f"- 총 메시지: {total_messages}건")
    print(f"- 생성된 페르소나: {personas}건")
    print()

    if sources:
        print("## 임포트된 CSV")
        for src in sources:
            d = dict(src)
            print(f"  - {d['chat_name']}: {d['message_count']}건 ({d['imported_at'][:16]})")


def main():
    init_db()

    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 build_persona.py {display_name}  # 데이터 덤프")
        print("  python3 build_persona.py --all            # 상위 20명 전체 덤프")
        print("  python3 build_persona.py --top 30         # 상위 30명 목록")
        print("  python3 build_persona.py --status          # 현황 요약")
        sys.exit(1)

    if sys.argv[1] == "--status":
        print_status()
    elif sys.argv[1] == "--top":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 30
        print_top(n)
    elif sys.argv[1] == "--all":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else TOP_N
        names = get_top_users(n)
        print(f"상위 {len(names)}명 데이터 덤프\n")
        for name in names:
            dump_user_data(name)
            print("\n" + "=" * 80 + "\n")
    else:
        display_name = " ".join(sys.argv[1:])
        dump_user_data(display_name)


if __name__ == "__main__":
    main()
