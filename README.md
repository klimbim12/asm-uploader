# 🍎 ASM 계정 일괄 업로드

애플 스쿨 매니저(Apple School Manager)에 관리형 Apple 계정을 **SFTP로 일괄 업로드**하는 웹앱입니다.
구글 시트(또는 엑셀 파일)의 각 시트를 `시트이름.csv`로 바꿔 `날짜.zip`으로 묶고, ASM SFTP의 `dropbox` 폴더에 올립니다.

## 기능
- 데이터 불러오기: 구글 시트 URL / 엑셀(.xlsx) / CSV 여러 개 / zip
- **✏️ 바로 작성**: 앱 안에서 6개 시트를 표로 채우고 엑셀로 저장하거나 바로 검사·업로드
- 예시 양식: [`examples/ASM_계정_예시.xlsx`](examples/ASM_계정_예시.xlsx) (가상 학교·가상 학생, 개인정보 없음)
- 업로드 전 검사: 필수 열, 빈 ID·중복 ID, locations·courses·classes·staff·students 사이 ID 연결
- 학년(grade_level)별 인원
- SFTP 연결 테스트, 업로드, 올린 zip 백업 내려받기
- **② 수정·확인**: 구글 시트·파일로 불러온 데이터도 표에서 바로 고치고 → 즉시 다시 검사 → 업로드
- 되돌리기·다시 실행 (⌘Z / ⌘⇧Z, 윈도우 Ctrl+Z / Ctrl+Shift+Z), 처음 상태로
- **학생 데이터는 저장하지 않음** (브라우저 탭 세션 메모리에만 있다가 탭을 닫으면 사라짐)
- SFTP 계정은 기본적으로 저장하지 않음. **'이 브라우저에 자동 저장'**을 켜면 그 브라우저의 localStorage에만 저장(서버 저장 없음, 끄면 즉시 삭제). 공용 PC에서는 끄세요.

## 시트 형식
시트 이름이 곧 CSV 파일 이름입니다: `students`, `staff`, `courses`, `classes`, `rosters`, `locations`
(열 구성은 [Apple의 SFTP 파일 형식](https://support.apple.com/guide/apple-school-manager/) 참고)

## 구글 시트 URL로 불러오려면
시트 공유를 **'링크가 있는 모든 사용자 – 뷰어'**로 해야 합니다.
학생 명단을 공개하고 싶지 않으면 *파일 → 다운로드 → Microsoft Excel(.xlsx)* 로 받아 파일로 올리세요.

## 웹으로 배포 (Streamlit Community Cloud, 무료)
1. https://share.streamlit.io 에 GitHub 계정으로 로그인
2. **Create app → Deploy a public app from GitHub**
3. Repository: `klimbim12/asm-uploader`, Branch: `main`, Main file: `app.py`
4. (선택) App URL을 `asm-uploader` 처럼 지정 → Deploy

> 브라우저만으로는 SFTP 접속이 불가능해서 GitHub Pages가 아닌 Streamlit 서버에서 실행합니다.
> 업로드하는 동안 계정 정보와 데이터가 Streamlit 서버를 거쳐 애플 서버로 전달됩니다(저장은 하지 않음).
> 이게 꺼려지면 아래처럼 내 컴퓨터에서 실행하세요.

## 내 컴퓨터에서 실행
- 맥: `ASM업로드_맥.command` 더블클릭
- 윈도우: `ASM업로드_윈도우.bat` 더블클릭 (Python 3.10+ 필요)
- 직접: `pip install -r requirements.txt` → `streamlit run app.py`
