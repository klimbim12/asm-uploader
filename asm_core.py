"""애플 스쿨 매니저(ASM) SFTP 일괄 업로드 - 핵심 기능 (화면과 분리)"""
import csv
import io
import os
import re
import zipfile
from datetime import datetime

import pandas as pd

SFTP_HOST_DEFAULT = "upload.appleschoolcontent.com"
SFTP_PORT_DEFAULT = 22
REMOTE_DIR_DEFAULT = "dropbox"

# ASM 표준 CSV 파일과 열 (Apple 문서 기준)
ASM_HEADERS = {
    "students": ["person_id", "person_number", "first_name", "middle_name", "last_name",
                 "grade_level", "email_address", "sis_username", "password_policy", "location_id"],
    "staff": ["person_id", "person_number", "first_name", "middle_name", "last_name",
              "email_address", "sis_username", "location_id"],
    "courses": ["course_id", "course_number", "course_name", "location_id"],
    "classes": ["class_id", "class_number", "course_id", "instructor_id",
                "instructor_id_2", "instructor_id_3", "location_id"],
    "rosters": ["roster_id", "class_id", "student_id"],
    "locations": ["location_id", "location_name"],
}
REQUIRED_SHEETS = ["students", "staff", "courses", "classes", "rosters", "locations"]


# ---------------------------------------------------------------- 정리
def clean_df(df: pd.DataFrame) -> pd.DataFrame:
    """모든 값을 문자열로, 머리글 공백 제거, 완전히 빈 행/열 제거"""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    df = df.fillna("").astype(str).apply(lambda s: s.str.strip())
    # 머리글도 비고 값도 다 빈 열 제거 (구글시트 빈 열, 'Unnamed: 3' 등)
    keep = [c for c in df.columns
            if not ((c == "" or c.startswith("Unnamed:")) and (df[c] == "").all())]
    df = df[keep]
    df = df[~(df == "").all(axis=1)].reset_index(drop=True)
    return df


def rows_to_df(rows):
    rows = [r for r in rows if any(str(v).strip() for v in r)]
    if not rows:
        return None
    header = [str(h).strip() for h in rows[0]]
    width = len(header)
    body = [(list(r) + [""] * width)[:width] for r in rows[1:]]
    return clean_df(pd.DataFrame(body, columns=header))


# ---------------------------------------------------------------- 읽기
def extract_sheet_id(url: str):
    m = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", url or "")
    return m.group(1) if m else None


def load_google_sheet(url: str) -> dict:
    """'링크가 있는 모든 사용자 보기' 공유된 구글 시트를 xlsx로 받아 시트별로 읽기"""
    import requests
    sid = extract_sheet_id(url)
    if not sid:
        raise ValueError("구글 스프레드시트 주소가 아닙니다. (…/spreadsheets/d/…/edit 형태)")
    export = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=xlsx"
    r = requests.get(export, timeout=30)
    ctype = r.headers.get("Content-Type", "")
    if r.status_code != 200 or "html" in ctype:
        raise PermissionError(
            "시트를 내려받지 못했습니다. 시트가 비공개라면 ① 공유 → '링크가 있는 모든 사용자(뷰어)'로 바꾸거나 "
            "② 파일 → 다운로드 → Microsoft Excel(.xlsx)로 받아서 파일로 올려 주세요."
        )
    return load_excel(io.BytesIO(r.content))


def load_excel(fileobj) -> dict:
    sheets = pd.read_excel(fileobj, sheet_name=None, dtype=str, header=None,
                           keep_default_na=False, engine="openpyxl")
    out = {}
    for name, raw in sheets.items():
        df = rows_to_df(raw.values.tolist())
        if df is not None:
            out[str(name).strip()] = df
    return out


def load_csv(name: str, data: bytes) -> dict:
    text = _decode(data)
    df = rows_to_df(list(csv.reader(io.StringIO(text))))
    return {os.path.splitext(os.path.basename(name))[0].strip(): df} if df is not None else {}


def load_zip(data: bytes) -> dict:
    out = {}
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for info in zf.infolist():
            base = os.path.basename(info.filename)
            if base.lower().endswith(".csv") and not base.startswith("._"):
                out.update(load_csv(base, zf.read(info)))
    return out


def load_sheet_text(data: bytes) -> dict:
    """'## Sheet name: students' 로 구분된 텍스트 내보내기 형식"""
    text = _decode(data)
    out, name, buf = {}, None, []

    def flush():
        if name is not None:
            df = rows_to_df(list(csv.reader(io.StringIO("\n".join(buf)))))
            if df is not None:
                out[name] = df

    for line in text.splitlines():
        m = re.match(r"^\s*##\s*Sheet name:\s*(.+?)\s*$", line)
        if m:
            flush()
            name, buf = m.group(1), []
        else:
            buf.append(line)
    flush()
    return out


def load_uploaded(name: str, data: bytes) -> dict:
    low = name.lower()
    if low.endswith((".xlsx", ".xlsm")):
        return load_excel(io.BytesIO(data))
    if low.endswith(".zip"):
        return load_zip(data)
    if low.endswith(".csv") and b"## Sheet name:" not in data[:200]:
        return load_csv(name, data)
    if b"## Sheet name:" in data:
        return load_sheet_text(data)
    return load_csv(name, data)


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp949"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace")


# ---------------------------------------------------------------- 검사
def validate(sheets: dict) -> tuple:
    """(오류 목록, 주의 목록) 반환. 오류가 있으면 업로드를 막음."""
    errors, warnings = [], []
    names = set(sheets)

    for req in REQUIRED_SHEETS:
        if req not in names:
            warnings.append(f"'{req}' 시트가 없습니다. (ASM은 6개 파일을 모두 받는 것이 일반적입니다)")
    for n in names - set(ASM_HEADERS):
        warnings.append(f"'{n}' 시트는 ASM 표준 이름이 아닙니다. 업로드에서 빼는 것을 권장합니다.")

    for n, df in sheets.items():
        if n not in ASM_HEADERS:
            continue
        cols = list(df.columns)
        missing = [c for c in ASM_HEADERS[n] if c not in cols]
        if missing:
            errors.append(f"[{n}] 필수 열이 없습니다: {', '.join(missing)}")
        dup_cols = sorted({c for c in cols if cols.count(c) > 1})
        if dup_cols:
            errors.append(f"[{n}] 같은 이름의 열이 여러 개입니다: {', '.join(dup_cols)}")
        key = ASM_HEADERS[n][0]
        if key in cols and not dup_cols:
            empty = df[df[key] == ""]
            if len(empty):
                errors.append(f"[{n}] {key}가 비어 있는 행이 {len(empty)}개 있습니다. ({', '.join(str(i + 1) for i in empty.index[:10])}번째 줄)")
            dups = df[(df[key] != "") & df[key].duplicated(keep=False)][key].unique().tolist()
            if dups:
                errors.append(f"[{n}] {key}가 중복됩니다: {', '.join(dups[:15])}{' …' if len(dups) > 15 else ''}")

    def ids(sheet, col):
        df = sheets.get(sheet)
        return set(df[col]) - {""} if df is not None and col in df.columns else None

    loc_ids = ids("locations", "location_id")
    if loc_ids is not None:
        for n in ("students", "staff", "courses", "classes"):
            used = ids(n, "location_id")
            if used:
                bad = sorted(used - loc_ids)
                if bad:
                    errors.append(f"[{n}] locations에 없는 location_id: {', '.join(bad)}")

    checks = [
        ("classes", "course_id", "courses", "course_id"),
        ("rosters", "class_id", "classes", "class_id"),
        ("rosters", "student_id", "students", "person_id"),
    ]
    for src, col, ref, refcol in checks:
        used, known = ids(src, col), ids(ref, refcol)
        if used and known is not None:
            bad = sorted(used - known)
            if bad:
                errors.append(f"[{src}] {ref}에 없는 {col}: {', '.join(bad[:15])}")

    staff_ids = ids("staff", "person_id")
    if staff_ids is not None and "classes" in sheets:
        cdf = sheets["classes"]
        used = set()
        for c in ("instructor_id", "instructor_id_2", "instructor_id_3"):
            if c in cdf.columns:
                used |= set(cdf[c]) - {""}
        bad = sorted(used - staff_ids)
        if bad:
            errors.append(f"[classes] staff에 없는 교사 ID: {', '.join(bad)}")

    # 학생·교사 아이디 겹침
    stu, stf = ids("students", "person_id"), staff_ids
    if stu and stf and stu & stf:
        errors.append(f"학생과 교사 person_id가 겹칩니다: {', '.join(sorted(stu & stf)[:10])}")

    return errors, warnings


# ---------------------------------------------------------------- 압축/업로드
def default_zip_name(now=None):
    from zoneinfo import ZoneInfo
    now = now or datetime.now(ZoneInfo("Asia/Seoul"))  # 서버가 다른 시간대여도 한국 날짜로
    return f"{now.strftime('%y%m%d')}.zip"


def build_zip(sheets: dict) -> bytes:
    """시트마다 '시트이름.csv'(UTF-8)로 만들어 zip 하나로 묶기"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, df in sheets.items():
            s = io.StringIO()
            df.to_csv(s, index=False, lineterminator="\n")
            zf.writestr(f"{name}.csv", s.getvalue().encode("utf-8"))
    return buf.getvalue()


def unique_path(directory, filename):
    name, ext = os.path.splitext(filename)
    cand, i = filename, 1
    while os.path.exists(os.path.join(directory, cand)):
        cand = f"{name}-{i}{ext}"
        i += 1
    return os.path.join(directory, cand)


def save_backup(zip_bytes: bytes, backup_dir: str, filename: str) -> str:
    os.makedirs(backup_dir, exist_ok=True)
    path = unique_path(backup_dir, filename)
    with open(path, "wb") as f:
        f.write(zip_bytes)
    return path


def sftp_upload(zip_bytes, filename, user, password,
                host=SFTP_HOST_DEFAULT, port=SFTP_PORT_DEFAULT, remote_dir=REMOTE_DIR_DEFAULT,
                test_only=False):
    """SFTP로 remote_dir/filename 에 올리기. test_only면 로그인과 폴더 확인만."""
    import paramiko
    transport = paramiko.Transport((host, int(port)))
    transport.banner_timeout = 30
    try:
        try:
            transport.connect(username=user, password=password)
        except paramiko.AuthenticationException:
            raise PermissionError("SFTP 로그인 실패: 사용자 이름 또는 암호를 확인하세요.")
        sftp = paramiko.SFTPClient.from_transport(transport)
        try:
            listing = sftp.listdir(remote_dir) if remote_dir else sftp.listdir()
            if test_only:
                return f"연결 성공 · '{remote_dir or '/'}' 폴더 확인 (파일 {len(listing)}개)"
            remote = f"{remote_dir.rstrip('/')}/{filename}" if remote_dir else filename
            sftp.putfo(io.BytesIO(zip_bytes), remote, file_size=len(zip_bytes))
            return remote
        finally:
            sftp.close()
    finally:
        transport.close()


# ---------------------------------------------------------------- 예시 / 빈 양식
def example_sheets() -> dict:
    """개인정보가 전혀 없는 가상 예시 (가상 학교·가상 ID·고전 소설 속 이름)"""
    loc = "SCH01"
    students = [
        ("s260301", "길동", "홍", "3-1"), ("s260302", "춘향", "성", "3-1"),
        ("s260303", "몽룡", "이", "3-1"), ("s260304", "청", "심", "3-2"),
        ("s260305", "흥부", "박", "3-2"), ("s260306", "콩쥐", "김", "3-2"),
    ]
    stu = pd.DataFrame([{
        "person_id": pid, "person_number": pid, "first_name": fn, "middle_name": "",
        "last_name": ln, "grade_level": gl, "email_address": "", "sis_username": pid,
        "password_policy": "4", "location_id": loc} for pid, fn, ln, gl in students])
    staff = pd.DataFrame([{
        "person_id": pid, "person_number": pid, "first_name": fn, "middle_name": "",
        "last_name": ln, "email_address": "", "sis_username": pid, "location_id": loc}
        for pid, fn, ln in [("t2601", "선생", "가"), ("t2602", "선생", "나")]])
    courses = pd.DataFrame([{"course_id": "정보", "course_number": "", "course_name": "정보", "location_id": loc}])
    classes = pd.DataFrame([
        {"class_id": "정보-3-1", "class_number": "", "course_id": "정보", "instructor_id": "t2601",
         "instructor_id_2": "", "instructor_id_3": "", "location_id": loc},
        {"class_id": "정보-3-2", "class_number": "", "course_id": "정보", "instructor_id": "t2602",
         "instructor_id_2": "", "instructor_id_3": "", "location_id": loc}])
    rosters = pd.DataFrame([
        {"roster_id": f"R{i:05d}", "class_id": "정보-" + gl, "student_id": pid}
        for i, (pid, _, _, gl) in enumerate(students, 1)])
    locations = pd.DataFrame([{"location_id": loc, "location_name": "예시초등학교"}])
    return {"students": stu, "staff": staff, "courses": courses, "classes": classes,
            "rosters": rosters, "locations": locations}


def blank_sheets() -> dict:
    return {n: pd.DataFrame(columns=cols) for n, cols in ASM_HEADERS.items()}


def build_xlsx(sheets: dict) -> bytes:
    """시트별 탭을 가진 엑셀 파일 (모든 칸을 텍스트로)"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    wb.remove(wb.active)
    head_fill = PatternFill("solid", fgColor="DCEBFF")
    for name, df in sheets.items():
        ws = wb.create_sheet(title=str(name)[:31])
        ws.append(list(df.columns))
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.fill = head_fill
        for row in df.fillna("").astype(str).values.tolist():
            ws.append(row)
        for row in ws.iter_rows():
            for cell in row:
                cell.number_format = "@"  # 0으로 시작하는 ID가 숫자로 바뀌지 않게
        for i, col in enumerate(df.columns, 1):
            width = max([len(str(col))] + [len(str(v)) for v in df[col].tolist()]) + 2
            ws.column_dimensions[ws.cell(1, i).column_letter].width = min(max(width, 8), 30)
        ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
