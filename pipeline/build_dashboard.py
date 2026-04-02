"""페르소나 마크다운을 HTML 대시보드로 변환한다."""

import html
import os
import re
import sys

from config import PERSONAS_DIR, PROJECT_ROOT

DASHBOARD_PATH = os.path.join(PROJECT_ROOT, "data", "dashboard.html")


# ── 마크다운 → HTML 변환 (표준 라이브러리만 사용) ──────────────────────


def _parse_meta(lines: list[str]) -> dict:
    """기본 정보 섹션에서 메타데이터를 추출한다."""
    meta: dict = {}
    for line in lines:
        if m := re.match(r"-\s+\*\*(.+?)\*\*:\s*(.+)", line):
            meta[m.group(1)] = m.group(2)
    return meta


def _md_to_html(md: str) -> str:
    """간이 마크다운 → HTML 변환."""
    out: list[str] = []
    in_ul = False
    in_table = False
    in_blockquote = False
    skip_header = False

    for raw_line in md.split("\n"):
        line = raw_line.rstrip()

        # 블록쿼트
        if line.startswith("> "):
            if not in_blockquote:
                if in_ul:
                    out.append("</ul>")
                    in_ul = False
                out.append("<blockquote>")
                in_blockquote = True
            text = _inline(line[2:])
            out.append(f"<p>{text}</p>")
            continue
        if in_blockquote and not line.startswith(">"):
            out.append("</blockquote>")
            in_blockquote = False

        # 빈 줄
        if not line.strip():
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if in_table:
                out.append("</tbody></table>")
                in_table = False
            continue

        # 테이블 구분선
        if re.match(r"\|[-\s|]+\|", line):
            continue

        # 테이블
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not in_table:
                if in_ul:
                    out.append("</ul>")
                    in_ul = False
                out.append('<table><thead><tr>')
                out.append("".join(f"<th>{_inline(c)}</th>" for c in cells))
                out.append("</tr></thead><tbody>")
                in_table = True
            else:
                out.append("<tr>")
                out.append("".join(f"<td>{_inline(c)}</td>" for c in cells))
                out.append("</tr>")
            continue

        # H1 (제목 — 카드 헤더에서 쓰므로 본문에선 스킵)
        if line.startswith("# ") and not line.startswith("## "):
            skip_header = True
            continue

        # H2
        if line.startswith("## "):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            out.append(f'<h2>{_inline(line[3:])}</h2>')
            continue

        # H3
        if line.startswith("### "):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            out.append(f'<h3>{_inline(line[4:])}</h3>')
            continue

        # 리스트
        if re.match(r"^- ", line):
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline(line[2:])}</li>")
            continue

        # 일반 텍스트
        if in_ul:
            out.append("</ul>")
            in_ul = False
        out.append(f"<p>{_inline(line)}</p>")

    if in_ul:
        out.append("</ul>")
    if in_table:
        out.append("</tbody></table>")
    if in_blockquote:
        out.append("</blockquote>")

    return "\n".join(out)


def _inline(text: str) -> str:
    """인라인 마크다운(볼드, 코드 등)을 HTML로 변환."""
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    return text


# ── 페르소나 파싱 ────────────────────────────────────────────────────


def _parse_persona(path: str) -> dict:
    """마크다운 파일에서 페르소나 정보를 추출한다."""
    with open(path, encoding="utf-8") as f:
        content = f.read()

    lines = content.split("\n")
    title = lines[0].lstrip("# ").strip() if lines else os.path.basename(path)

    # 기본 정보 추출
    meta_section = []
    in_meta = False
    for line in lines:
        if line.strip() == "## 기본 정보":
            in_meta = True
            continue
        if in_meta and line.startswith("## "):
            break
        if in_meta:
            meta_section.append(line)
    meta = _parse_meta(meta_section)

    # 메타데이터 섹션 추출
    metadata_section = []
    in_metadata = False
    for line in lines:
        if line.strip() == "## 메타데이터":
            in_metadata = True
            continue
        if in_metadata and line.startswith("## "):
            break
        if in_metadata:
            metadata_section.append(line)
    extra_meta = _parse_meta(metadata_section)
    meta.update(extra_meta)

    body_html = _md_to_html(content)

    return {
        "title": title,
        "nickname": meta.get("닉네임", title),
        "period": meta.get("활동 기간", ""),
        "messages": meta.get("메시지 수", ""),
        "rank": meta.get("활동 순위", ""),
        "chatroom": meta.get("채팅방", ""),
        "confidence": meta.get("신뢰도", ""),
        "body_html": body_html,
    }


# ── HTML 생성 ────────────────────────────────────────────────────────


def build_html(personas: list[dict]) -> str:
    """페르소나 리스트를 HTML 대시보드로 변환한다."""

    # 사이드바 카드
    sidebar_items = []
    for i, p in enumerate(personas):
        active = "active" if i == 0 else ""
        sidebar_items.append(f"""
      <button class="sidebar-card {active}" onclick="show({i})">
        <div class="sidebar-name">{html.escape(p['title'])}</div>
        <div class="sidebar-meta">{html.escape(p['messages'])} &middot; {html.escape(p['rank'])}</div>
      </button>""")

    # 메인 컨텐츠
    content_panels = []
    for i, p in enumerate(personas):
        display = "block" if i == 0 else "none"
        content_panels.append(f"""
      <article class="persona-content" id="p{i}" style="display:{display}">
        <header class="persona-header">
          <h1>{html.escape(p['title'])}</h1>
          <div class="header-badges">
            <span class="badge">{html.escape(p['period'])}</span>
            <span class="badge">{html.escape(p['messages'])}</span>
            <span class="badge">{html.escape(p['chatroom'])}</span>
            <span class="badge confidence-{p['confidence']}">{html.escape(p['confidence'])}</span>
          </div>
        </header>
        <div class="persona-body">
          {p['body_html']}
        </div>
      </article>""")

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Persona Dashboard</title>
<style>
  :root {{
    --bg: #0f1117;
    --surface: #1a1d27;
    --surface2: #242836;
    --border: #2e3345;
    --text: #e1e4ed;
    --text2: #8b90a0;
    --accent: #6c8aff;
    --accent2: #4c6ef5;
    --green: #51cf66;
    --orange: #ffa94d;
  }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    background: var(--bg);
    color: var(--text);
    display: flex;
    height: 100vh;
    overflow: hidden;
  }}

  /* 사이드바 */
  .sidebar {{
    width: 280px;
    min-width: 280px;
    background: var(--surface);
    border-right: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    overflow-y: auto;
  }}
  .sidebar-title {{
    padding: 20px;
    font-size: 14px;
    font-weight: 700;
    color: var(--text2);
    text-transform: uppercase;
    letter-spacing: 1.5px;
    border-bottom: 1px solid var(--border);
  }}
  .sidebar-count {{
    color: var(--accent);
    margin-left: 6px;
  }}
  .sidebar-card {{
    display: block;
    width: 100%;
    padding: 14px 20px;
    border: none;
    border-bottom: 1px solid var(--border);
    background: transparent;
    text-align: left;
    cursor: pointer;
    transition: background .15s;
    color: var(--text);
    font-family: inherit;
  }}
  .sidebar-card:hover {{ background: var(--surface2); }}
  .sidebar-card.active {{
    background: var(--surface2);
    border-left: 3px solid var(--accent);
  }}
  .sidebar-name {{
    font-size: 14px;
    font-weight: 600;
    margin-bottom: 4px;
  }}
  .sidebar-meta {{
    font-size: 12px;
    color: var(--text2);
  }}

  /* 메인 */
  .main {{
    flex: 1;
    overflow-y: auto;
    padding: 32px 40px;
  }}
  .persona-header {{
    margin-bottom: 28px;
    padding-bottom: 20px;
    border-bottom: 1px solid var(--border);
  }}
  .persona-header h1 {{
    font-size: 26px;
    font-weight: 700;
    margin-bottom: 12px;
  }}
  .header-badges {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .badge {{
    display: inline-block;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 500;
    background: var(--surface2);
    color: var(--text2);
    border: 1px solid var(--border);
  }}
  .badge.confidence-높음 {{ color: var(--green); border-color: var(--green); }}
  .badge.confidence-중간 {{ color: var(--orange); border-color: var(--orange); }}

  /* 본문 */
  .persona-body h2 {{
    font-size: 18px;
    font-weight: 700;
    margin: 28px 0 12px;
    padding-bottom: 6px;
    border-bottom: 1px solid var(--border);
    color: var(--accent);
  }}
  .persona-body h3 {{
    font-size: 15px;
    font-weight: 600;
    margin: 18px 0 8px;
    color: var(--text);
  }}
  .persona-body p {{
    font-size: 14px;
    line-height: 1.7;
    margin-bottom: 6px;
    color: var(--text);
  }}
  .persona-body ul {{
    padding-left: 20px;
    margin-bottom: 10px;
  }}
  .persona-body li {{
    font-size: 14px;
    line-height: 1.7;
    margin-bottom: 4px;
  }}
  .persona-body strong {{ color: #fff; }}
  .persona-body code {{
    background: var(--surface2);
    padding: 2px 6px;
    border-radius: 4px;
    font-size: 13px;
    color: var(--accent);
  }}
  .persona-body blockquote {{
    margin: 12px 0;
    padding: 12px 16px;
    border-left: 3px solid var(--accent2);
    background: var(--surface);
    border-radius: 0 8px 8px 0;
  }}
  .persona-body blockquote p {{
    color: var(--text2);
    font-size: 13px;
    font-style: italic;
  }}
  .persona-body table {{
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0;
    font-size: 13px;
  }}
  .persona-body th {{
    text-align: left;
    padding: 10px 12px;
    background: var(--surface2);
    border-bottom: 2px solid var(--border);
    font-weight: 600;
    color: var(--accent);
  }}
  .persona-body td {{
    padding: 10px 12px;
    border-bottom: 1px solid var(--border);
    line-height: 1.6;
  }}

  /* 빈 상태 */
  .empty {{
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100%;
    color: var(--text2);
    font-size: 16px;
  }}

  /* 반응형 */
  @media (max-width: 768px) {{
    .sidebar {{ width: 220px; min-width: 220px; }}
    .main {{ padding: 20px; }}
  }}
</style>
</head>
<body>
  <nav class="sidebar">
    <div class="sidebar-title">Personas<span class="sidebar-count">{len(personas)}</span></div>
    {"".join(sidebar_items) if sidebar_items else '<div class="empty">페르소나 없음</div>'}
  </nav>
  <main class="main">
    {"".join(content_panels) if content_panels else '<div class="empty">data/personas/ 에 마크다운 파일을 추가하세요</div>'}
  </main>
<script>
function show(idx) {{
  document.querySelectorAll('.persona-content').forEach(el => el.style.display = 'none');
  document.querySelectorAll('.sidebar-card').forEach(el => el.classList.remove('active'));
  document.getElementById('p' + idx).style.display = 'block';
  document.querySelectorAll('.sidebar-card')[idx].classList.add('active');
}}
</script>
</body>
</html>"""


# ── 메인 ─────────────────────────────────────────────────────────────


def main():
    if not os.path.isdir(PERSONAS_DIR):
        print(f"디렉토리 없음: {PERSONAS_DIR}", file=sys.stderr)
        sys.exit(1)

    md_files = sorted(
        f for f in os.listdir(PERSONAS_DIR) if f.endswith(".md")
    )

    if not md_files:
        print("페르소나 파일이 없습니다.", file=sys.stderr)
        sys.exit(1)

    personas = []
    for f in md_files:
        path = os.path.join(PERSONAS_DIR, f)
        personas.append(_parse_persona(path))
        print(f"  + {f}")

    with open(DASHBOARD_PATH, "w", encoding="utf-8") as fh:
        fh.write(build_html(personas))

    print(f"\n대시보드 생성: {DASHBOARD_PATH}")
    print(f"페르소나 {len(personas)}명")


if __name__ == "__main__":
    main()
