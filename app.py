"""애플 스쿨 매니저 계정 일괄 업로드 (Streamlit)
실행: streamlit run app.py
"""
import streamlit as st

import asm_core as core

APP_NAME = "ASM 계정 업로드"
# 웹앱(서버)에서 돌아가므로 서버에는 아무것도 저장하지 않습니다.
# 계정·암호·학생 데이터는 이 브라우저 탭의 세션 메모리에만 있고, 탭을 닫으면 사라집니다.

st.set_page_config(page_title=APP_NAME, page_icon="🍎", layout="wide")

ss = st.session_state
ss.setdefault("sheets", None)
ss.setdefault("source", "")
ss.setdefault("last_upload", None)

# ---------------------------------------------------------------- 사이드바: SFTP 계정
with st.sidebar:
    st.header("🔐 SFTP 계정")
    st.caption("ASM → 설정 → 데이터 소스 → SFTP에서 확인한 계정을 넣으세요.")
    user = st.text_input("사용자 이름", placeholder="0000000000000000@sftp.apple.com",
                         autocomplete="off")
    pw = st.text_input("암호", type="password", autocomplete="new-password")
    st.caption("🔒 계정과 암호는 저장되지 않습니다. 탭을 닫거나 새로고침하면 사라지니 매번 입력하세요.")

    with st.expander("고급 설정"):
        host = st.text_input("호스트", value=core.SFTP_HOST_DEFAULT)
        port = st.number_input("포트", value=core.SFTP_PORT_DEFAULT, step=1)
        remote_dir = st.text_input("업로드 폴더", value=core.REMOTE_DIR_DEFAULT)

    if st.button("🔌 연결 테스트", width="stretch", disabled=not (user and pw)):
        with st.spinner("SFTP 연결 중…"):
            try:
                msg = core.sftp_upload(b"", "", user, pw, host, port, remote_dir, test_only=True)
                st.success(msg)
            except Exception as e:
                st.error(f"연결 실패: {e}")

# ---------------------------------------------------------------- 본문
st.title("🍎 애플 스쿨 매니저 계정 일괄 업로드")
st.caption("구글 시트나 파일의 각 시트를 `시트이름.csv`로 바꿔 zip으로 묶은 뒤, ASM SFTP `dropbox` 폴더에 올립니다.")

st.subheader("① 데이터 불러오기")
tab_url, tab_file, tab_edit = st.tabs(["🔗 구글 시트 주소", "📄 파일 올리기", "✏️ 바로 작성"])

EXAMPLE_XLSX = core.build_xlsx(core.example_sheets())
SHEET_GUIDE = {
    "students": "학생 1명당 1줄 · person_id는 학교 안에서 겹치면 안 돼요 · password_policy 4 = 4자리 숫자 암호",
    "staff": "교사 1명당 1줄 · person_id가 학생 ID와 겹치면 안 돼요",
    "courses": "과목(코스) · 예: 정보",
    "classes": "수업 반 · course_id는 courses에, instructor_id는 staff에 있어야 해요",
    "rosters": "어느 학생이 어느 수업 반에 속하는지 · class_id·student_id가 각각 classes·students에 있어야 해요",
    "locations": "학교(위치) · 다른 시트의 location_id와 같아야 해요",
}

with tab_url:
    url = st.text_input("구글 스프레드시트 URL",
                        placeholder="https://docs.google.com/spreadsheets/d/…/edit")
    st.caption("시트 공유가 **'링크가 있는 모든 사용자 – 뷰어'** 여야 바로 읽을 수 있어요. "
               "학생 정보가 담긴 시트를 공개하기 싫다면 옆 탭에서 .xlsx 파일로 올리세요.")
    if st.button("시트 불러오기", type="primary", disabled=not url):
        with st.spinner("구글 시트 내려받는 중…"):
            try:
                ss.sheets = core.load_google_sheet(url)
                ss.source = "구글 시트"
            except Exception as e:
                ss.sheets = None
                st.error(str(e))

with tab_file:
    files = st.file_uploader(
        "엑셀(.xlsx), CSV 여러 개, zip, 또는 시트 텍스트 내보내기 파일",
        type=None, accept_multiple_files=True,
        help="구글 시트: 파일 → 다운로드 → Microsoft Excel(.xlsx)")
    with st.container(border=True):
        st.markdown("**📥 예시 파일** — 시트 6개(students·staff·courses·classes·rosters·locations)가 들어 있는 양식이에요. "
                    "가상 학교·가상 학생이라 개인정보는 없어요.")
        st.download_button("예시 엑셀 내려받기 (ASM_계정_예시.xlsx)", EXAMPLE_XLSX,
                           file_name="ASM_계정_예시.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.caption("구글 시트로 쓰려면: 구글 드라이브에 이 파일을 올리고 열기 → 파일 → Google Sheets로 저장. "
                   "시트(탭) 이름은 바꾸지 마세요.")
    if files and st.button("파일 불러오기", type="primary"):
        merged = {}
        try:
            for f in files:
                merged.update(core.load_uploaded(f.name, f.getvalue()))
            ss.sheets = merged or None
            ss.source = ", ".join(f.name for f in files)
            if not merged:
                st.error("읽을 수 있는 시트가 없습니다.")
        except Exception as e:
            ss.sheets = None
            st.error(f"파일을 읽지 못했습니다: {e}")

with tab_edit:
    st.caption("앱 안에서 바로 표를 채워요. 행 추가는 표 맨 아래 빈 줄, 삭제는 행 왼쪽을 선택한 뒤 휴지통. "
               "엑셀·구글 시트에서 여러 칸을 복사해 붙여 넣을 수도 있어요.")
    ss.setdefault("draft", None)
    ss.setdefault("draft_ver", 0)
    b1, b2, b3 = st.columns(3)
    start = None
    if b1.button("예시로 시작", width="stretch"):
        start = core.example_sheets()
    if b2.button("빈 양식으로 시작", width="stretch"):
        start = core.blank_sheets()
    if b3.button("불러온 데이터 고치기", width="stretch", disabled=not ss.sheets):
        start = {n: df.copy() for n, df in ss.sheets.items()}
    if start is not None:
        ss.draft, ss.draft_ver = start, ss.draft_ver + 1

    if ss.draft is None:
        st.info("위 버튼 중 하나를 눌러 시작하세요.")
    else:
        edited = {}
        for n, t in zip(ss.draft, st.tabs([f"{n}" for n in ss.draft])):
            with t:
                if n in SHEET_GUIDE:
                    st.caption(SHEET_GUIDE[n])
                edited[n] = st.data_editor(
                    ss.draft[n].astype(str), key=f"ed_{n}_{ss.draft_ver}", num_rows="dynamic",
                    width="stretch", hide_index=True,
                    column_config={c: st.column_config.TextColumn(c) for c in ss.draft[n].columns})
        edited = {n: core.clean_df(df) for n, df in edited.items()}
        e1, e2 = st.columns(2)
        e1.download_button("💾 엑셀로 저장", core.build_xlsx(edited), file_name="ASM_계정.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           width="stretch")
        if e2.button("✅ 이 내용으로 검사·업로드", type="primary", width="stretch"):
            ss.sheets, ss.source = edited, "바로 작성"
        st.caption("작성한 내용은 저장되지 않아요. 새로고침하면 사라지니 '엑셀로 저장'으로 받아 두세요.")

sheets = ss.sheets
if not sheets:
    st.info("데이터를 불러오면 여기에 시트 미리보기와 검사 결과가 나옵니다.")
    st.stop()

# ---------------------------------------------------------------- ② 확인
st.subheader("② 확인")
st.caption(f"불러온 곳: {ss.source}")

all_names = list(sheets)
default_sel = [n for n in all_names if n in core.ASM_HEADERS] or all_names
selected = st.multiselect("업로드할 시트", all_names, default=default_sel)
chosen = {n: sheets[n] for n in selected}

cols = st.columns(max(len(all_names), 1))
for c, n in zip(cols, all_names):
    c.metric(n + ("" if n in selected else " (제외)"), f"{len(sheets[n])}행")

errors, warnings = core.validate(chosen)
if errors:
    st.error("**업로드 전에 고쳐야 할 문제**\n\n" + "\n".join(f"- {e}" for e in errors))
if warnings:
    st.warning("**확인해 보세요**\n\n" + "\n".join(f"- {w}" for w in warnings))
if not errors and not warnings:
    st.success("검사 통과 ✅ 형식·중복·ID 연결에 문제가 없습니다.")

if "students" in chosen and "grade_level" in chosen["students"].columns:
    with st.expander("학생 grade_level별 인원"):
        st.dataframe(chosen["students"]["grade_level"].value_counts().rename("인원").sort_index(),
                     width="content")

for n in selected:
    with st.expander(f"📋 {n}.csv 미리보기 ({len(sheets[n])}행)"):
        st.dataframe(sheets[n], width="stretch", hide_index=True)

# ---------------------------------------------------------------- ③ 업로드
st.subheader("③ 업로드")
zip_name = st.text_input("zip 파일 이름", value=core.default_zip_name())
if not zip_name.lower().endswith(".zip"):
    zip_name += ".zip"

zip_bytes = core.build_zip(chosen) if chosen else b""
c1, c2 = st.columns(2)
c1.download_button("⬇️ zip만 내려받기 (업로드 안 함)", zip_bytes, file_name=zip_name,
                   mime="application/zip", disabled=not chosen, width="stretch")

force = False
if errors:
    force = st.checkbox("문제가 있지만 그래도 업로드하겠습니다")
ready = bool(chosen) and bool(user and pw) and (not errors or force)
if not (user and pw):
    c2.info("왼쪽에 SFTP 사용자 이름과 암호를 넣으세요.")

if c2.button("🚀 ASM에 업로드", type="primary", disabled=not ready, width="stretch"):
    with st.status("업로드 중…", expanded=True) as status:
        try:
            st.write(f"📦 압축 완료: {zip_name} ({len(zip_bytes):,} bytes, {len(chosen)}개 CSV)")
            remote = core.sftp_upload(zip_bytes, zip_name, user, pw, host, port, remote_dir)
            st.write(f"🚀 SFTP 업로드 성공: {remote}")
            ss.last_upload = (zip_name, zip_bytes)
            status.update(label="모든 작업 완료 ✨", state="complete")
            st.balloons()
            st.info("ASM → 설정 → 데이터 소스에서 업로드 처리 결과(활동)를 확인하세요. 반영까지 몇 분 걸릴 수 있어요.")
        except Exception as e:
            status.update(label="업로드 실패", state="error")
            st.error(f"❌ 오류: {e}")

if ss.last_upload:
    name, data = ss.last_upload
    st.download_button(f"📁 방금 올린 {name} 백업 내려받기", data, file_name=name,
                       mime="application/zip")
    st.caption("웹앱은 서버에 백업을 남기지 않아요. 기록이 필요하면 내려받아 드라이브 백업 폴더에 넣어 두세요.")
