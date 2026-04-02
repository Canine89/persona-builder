"""프로젝트 경로 및 설정."""

import os

# 프로젝트 루트
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
PERSONAS_DIR = os.path.join(DATA_DIR, "personas")
SQLITE_PATH = os.path.join(DATA_DIR, "persona-builder.sqlite")

# 시스템 메시지 패턴 (입장/퇴장/내보내기 등)
SYSTEM_MESSAGE_SUFFIXES = [
    "님이 들어왔습니다.",
    "님이 나갔습니다.",
    "님을 내보냈습니다.",
    "님이 강퇴당했습니다.",
]

# 봇 유저 (수집 시 제외)
BOT_USERS = {"오픈채팅봇"}

# 페르소나 생성 대상: 메시지 수 상위 N명
TOP_N = 20


def is_system_message(user: str, message: str) -> bool:
    """시스템 메시지 여부를 판단한다."""
    return any(message.endswith(s) for s in SYSTEM_MESSAGE_SUFFIXES)
