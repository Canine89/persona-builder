# persona-builder

카카오톡 오픈채팅 CSV 데이터를 수집하여 참여자 페르소나 마크다운을 생성한다.

## 구조

```
persona-builder/
├── CLAUDE.md
├── pipeline/
│   ├── pyproject.toml      # 의존성 (표준 라이브러리만 사용)
│   ├── config.py           # 경로, 시스템 메시지 필터
│   ├── db.py               # SQLite 헬퍼
│   ├── schema.sql          # DB 스키마
│   ├── ingest_chat.py      # 카카오톡 CSV 수집
│   └── build_persona.py    # 페르소나 재료 추출 (stdout)
└── data/
    ├── personas/            # 생성된 페르소나 마크다운
    └── persona-builder.sqlite  # 수집 데이터 (런타임 생성)
```

## 사전 조건

- **Python 3.11+**: `cd pipeline && uv sync`
- **카카오톡 CSV**: `Date,User,Message` 컬럼 형식

## 페르소나 생성 워크플로

### 1. CSV 수집
```bash
cd pipeline && uv run python3 ingest_chat.py /path/to/KakaoTalk_Chat_xxx.csv
```

### 2. 현황 확인
```bash
cd pipeline && uv run python3 build_persona.py --status
cd pipeline && uv run python3 build_persona.py --top 30
```

### 3. 재료 추출
```bash
cd pipeline && uv run python3 build_persona.py {닉네임}      # 특정 유저
cd pipeline && uv run python3 build_persona.py --all          # 상위 20명 전체
cd pipeline && uv run python3 build_persona.py --all 10       # 상위 10명
```
SQLite에서 월별 균등 샘플링한 메시지를 stdout으로 출력한다.
`--all`은 `config.py`의 `TOP_N`(기본 20) 기준으로 상위 유저만 추출한다.

### 4. 페르소나 작성 (Claude Code가 직접 수행)

Step 3 출력을 읽고 다음 6가지 관점으로 분석하여 `data/personas/{닉네임}.md`에 저장한다:

1. **전문 분야**: 자주 언급하는 주제, 권위 있게 답하는 영역
2. **대화 참여 패턴**: 질문 vs 답변 비율, 대화 주도 성향
3. **주제별 입장**: 기술, 도구, 방법론 등에서의 실제 포지션
4. **영향력**: 다른 참여자에게 추천/조언하는 영역
5. **시간에 따른 변화**: 초기 vs 최근의 관심사/관점 변화
6. **커뮤니케이션 스타일**: 말투, 길이, 이모지 사용 — 간략히

### 페르소나 마크다운 형식

```markdown
# {닉네임}

## 기본 정보
- 닉네임, 활동 기간, 메시지 수

## 전문 분야
### 핵심 전문
### 보조 전문

## 커뮤니케이션 스타일

## 대화 참여 패턴
### 질문 vs 답변
### 대화 주도 성향

## 주제별 입장

## 시간에 따른 변화

## 영향력 & 추천 패턴

## 대표 발언
실제 채팅에서 추출한 대표 인용문 (5~10개)

## 메타데이터
- 데이터 기반: 메시지 N건
- 채팅방: {채팅방 이름}
- 마지막 업데이트: {오늘 날짜}
- 신뢰도: 높음/중간/낮음
```

데이터가 많으면 서브에이전트를 사용하여 배치별로 분석 후 종합한다.

## 현황 확인

```bash
cd pipeline && uv run python3 build_persona.py --status
```
