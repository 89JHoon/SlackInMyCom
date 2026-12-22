# SlackInMyCom 개발 기록

## 2026-12-21 Windows

GitHub main의 초기 커밋 a2e1ecf에는 README만 있었다. setup/windows에서 개발 지침과 로컬 데이터 제외 규칙을 준비했다.

사용자 설명에 따르면 Mac에서 Slack API 연결, 메시지 수집 및 저장, 열람 화면과 검색까지 구현했다. 소스와 실행 결과는 아직 확인하지 못했다.

## 다음 작업

1. Mac 원본을 보존하고 별도 폴더에 이 저장소를 복제한다. 기존 소스만 새 브랜치에 옮긴다. 숨김 파일, 설정, 하드코딩된 토큰, 사용자 데이터를 확인한다.
2. 기존 기술 스택과 DB 구조를 확인하고 실행 방법을 기록한다. Windows에서 가상 메시지로 중복 수집 방지와 한글 검색을 검증한다.
3. 두 기기에서 같은 메시지를 조회할 방법을 결정한다. Git은 소스 관리에만 사용한다.
4. 동료 배포 전에 계정별 인증과 데이터 분리, 워크스페이스 보관 정책, 설치 및 삭제 절차를 확인한다.
demo.cmd 또는 python demo.py로 샘플을 조회한다. 실제 Slack 연결은 미구현이다. slack-manifest.json은 공개 채널 읽기용 사용자 권한만 요청한다.

기존 GPT Slack 연결에서 사용자가 지정한 범위만 조회한다. 새 앱 설치는 필요 없다. SlackInMyCom.cmd 또는 python archive.py로 실행한다. JSON 배열의 각 객체는 url(고유 원문 링크), channel, author, sent(동일 시간대 ISO 날짜시각), body 문자열을 사용한다. 파일은 저장소 밖에 둔다. 같은 URL은 갱신한다. 사용자 홈의 .slackinmycom.sqlite에 평문 저장한다. 자동 동기화는 지원하지 않는다.
채널·기간 필터, 전문 보기, Slack 링크 열기 추가. demo.cmd도 archive.py --demo를 사용한다. Windows에서 python archive.py --test 통과. macOS와 실제 Slack 링크 이동은 미검증.
동료 배포용 HTML 추가. JS 모의 화면 테스트 및 Python 소스 테스트 수행. PyInstaller 6.22.3 빌드는 이 PC의 앱 제어 정책으로 실행 차단. 브라우저 수동 확인과 서명된 빌드 검증 필요.
브라우저 선택 저장과 복원, 삭제 추가. 가상 데이터 Node 모의 테스트 통과. 로컬 파일 브라우저 검증은 정책으로 차단됨.
채널 사이드바와 날짜별 대화 보기 추가. Node 모의 테스트로 채널과 검색 조합, 61건 페이지 확장, 보관과 복원 검증. 브라우저 시각 검증은 미완료.
브라우저 버전에 스레드, 즐겨찾기, 첨부파일 메타데이터 관리 추가. node browser-test.cjs 통과. 실제 브라우저와 로그인된 Slack 파일 접근은 미검증.
개발 완료 시 GitHub 푸시와 원격 확인을 기본 작업으로 기록했다. node browser-test.cjs와 python archive.py --test 통과.
IndexedDB 오프라인 사본 연결, 이미지 미리보기, 내려받기, 삭제 추가. Node 모의 저장소와 Python 테스트 통과. 실제 브라우저 재시작 후 복원 및 다운로드는 미검증.
SIMC1 메시지·첨부파일 통합 백업 및 병합 복원 구현. Node 모의 테스트에서 4MiB 경계, 잘린 파일 및 손상, 링크 전용, 중복 보존, 사본 쓰기 실패 시 메시지 복구 확인. Python 테스트 통과. 실기기 간 전송은 미검증.
