# Shorts Studio

Mac 한 대에서 영상 구간을 선택하고 한국어 제목과 자막을 입혀 세로 MP4를 만드는 편집기입니다. 사용 권한을 확보한 H.264 MP4(AAC 또는 오디오 없음)를 사용하세요. 외부 서비스에 업로드하지 않습니다.

## 실행

현재 작업 폴더에는 설치와 빌드가 완료되어 있습니다. 서버를 다시 시작할 때 프로젝트 루트에서 다음 명령을 실행합니다.

```sh
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

[로컬 편집기](http://127.0.0.1:8000)를 엽니다. 종료는 터미널에서 Ctrl+C입니다. 같은 데이터 디렉터리에는 서버 하나만 실행합니다.

## 새 Mac에 설치

Apple Silicon, Homebrew, Python 3.12, Node 24, pnpm 12 기준입니다. Apple SD Gothic Neo는 macOS 내장 글꼴을 사용하며 파일을 재배포하지 않습니다.

```sh
brew install uv node pnpm ffmpeg-full whisper-cpp
uv venv --python 3.12
uv pip install -r requirements.txt
(cd frontend && pnpm install --frozen-lockfile && pnpm build)
mkdir -p data
curl -fLsS https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin -o data/ggml-tiny.bin
```

마지막 명령은 자동 자막용입니다. 다른 다국어 모델을 쓰려면 서버 시작 전에 `export WHISPER_MODEL="/절대/경로/ggml-small.bin"`을 설정합니다. 모델이 없어도 수동 편집과 출력이 가능합니다. 시작 시 검사 결과는 [/api/health](http://127.0.0.1:8000/api/health)에서 확인합니다. 개발 시 백엔드를 실행하고 별도 터미널에서 `cd frontend && pnpm dev`로 Vite 프록시를 사용합니다.

## 첫 클립

1. 영상 가져오기에서 MP4를 선택하고 출처와 사용 허가 메모를 입력합니다.
2. 원본 기준 밀리초로 구간을 지정합니다. Space로 재생하고 I와 O로 경계를 정합니다. 샘플은 종료 67000, 시작 42000을 입력합니다.
3. 제목과 강조 구절을 입력합니다. 자막 탭에서 직접 행을 추가하거나 자동 자막 생성 후 작업 탭에서 후보를 확인하고 적용합니다. 인식 오류와 고유명사를 확인하세요. 편집한 자막은 자막 탭의 SRT 저장으로 받습니다.
4. 가운데 미리보기는 근사치입니다. 검수 영상 만들기로 전체 구간을 540×960으로 확인하세요. 내보내기에서 권리와 내용을 점검하고 MP4 만들기를 누릅니다. 작업 탭에서 결과를 재생하거나 다운로드합니다.
5. 새 클립은 빈 채널 설정으로 시작합니다. 저장 전 초안은 같은 브라우저의 로컬 저장소에, 저장한 내용은 SQLite에 보관합니다. 자동 자막 적용은 현재 자막 목록 전체를 교체합니다.

## 재현과 테스트

```sh
bash tests/sample.sh
.venv/bin/python -m backend.media.render data/sample.mp4 sample.json data/result.mp4
/opt/homebrew/opt/ffmpeg-full/bin/ffprobe -v error -show_streams data/result.mp4
.venv/bin/python -m tests.check
WHISPER_MODEL=/nonexistent .venv/bin/python -m tests.check
.venv/bin/python tests/restart.py
.venv/bin/python tests/browser.py
(cd frontend && pnpm build)
```

이미 생성된 샘플은 재사용할 수 있습니다. CLI는 기존 출력 파일을 덮어쓰지 않으므로 재실행할 때 새 파일명을 지정하세요. 브라우저 테스트는 빌드한 프론트엔드와 설치된 Chrome을 사용하며 임시 DB와 18654 포트를 사용합니다.

| 단계 | Mac에서 확인한 결과 |
| --- | --- |
| M1 | 90초 합성 패턴에서 25초 추출. H.264 1080×1920 30fps, AAC 48kHz. 두 트랙 모두 0~25초. 1·12·24초 프레임의 한글, 자막 공백, 네 모서리 확인 |
| M2 | Chrome 업로드, 초안 새로고침, 수동 자막, MP4 다운로드 통과. API에서 손상 파일, 한글·따옴표 파일명, 잘못된 시간, Range, 버전 충돌, 무음 영상, 취소 후 재실행, 프리셋 분리, 두 번째 출력 후 첫 파일 보존 확인. 별도 프로세스에서 저장본 복구와 중단 작업 실패 전환 확인 |
| M3 | 모의 JSON 시간 환산과 실제 whisper.cpp tiny 추론을 별도로 시험. macOS Yuna 합성 발화의 원본 1000~4380ms가 SRT 0~3380ms로 변환됨. 무음 트랙과 모델 미설치 조건 통과 |

실제 촬영본의 한국어 인식률, 체감 음성 동기, 휴대폰 앱의 버튼 가림, 첫 10편 제작 시간은 아직 측정하지 않았습니다. 테스트 신호음을 음성으로 오인한 사례가 있습니다. 게시 전 직접 검수하세요.

## 저장과 정리

- data/sources에 원본 사본, data/exports에 작업별 MP4와 전사 SRT, data/studio.sqlite에 편집본과 작업 이력을 저장합니다. 프로젝트 삭제 시 앱 사본과 결과물이 함께 삭제됩니다. 외부 원본과 별도 다운로드는 유지됩니다.
- 정상 종료한 작업의 임시 파일은 자동 정리됩니다. 비정상 종료 후에는 서버를 중지하고 data/jobs와 data/exports 아래 남은 tmp 접두사의 임시 디렉터리만 확인해 정리합니다. 백업할 때는 서버를 중지하고 data 전체를 복사합니다.
- 후속 실험인 후보 추천, 제목 생성, 일괄 처리와 자동 게시 기능은 포함하지 않습니다.
