# ba-arch-theme

Arch Linux + KDE Plasma 의 **부팅부터 바탕화면까지** 블루 아카이브 테마로 꾸미는 도구입니다.
이미지, 문구, 색, 위치는 웹 화면에서 미리 보면서 바꿀 수 있습니다.

| 단계 | 내용 |
|---|---|
| GRUB | 배경 + 반투명 메뉴 패널, 카운트다운 바 |
| 부팅 / 종료 | Plymouth. 부팅 로그 대신 캐릭터 점프 + 픽셀 로딩바 |
| 로그인 | SDDM. 게임 타이틀 화면 → 로그인 카드 |
| 데스크톱 | 바탕화면, 잠금화면, 유저 아이콘, 로그인 직후 스플래시 |
| 한글 입력 (별도) | Fcitx5 + 오른쪽 Alt 한/영 |

> 비공식 팬 프로젝트이며 NEXON, NEXON Games 와 관련이 없습니다. 아래 스크린샷을 빼면 **이미지는 이 저장소에 들어 있지 않습니다.** 직접 받아서 올려야 합니다.

## 스크린샷

| GRUB | 부팅 |
|---|---|
| ![아로나 배경 위에 반투명 메뉴 패널이 있는 GRUB 화면](docs/screenshots/grub.jpg) | ![게임개발부 캐릭터가 차례로 뛰고 로딩바가 차는 부팅 화면](docs/screenshots/boot.webp) |
| **로그인 시작 화면** | **로그인 카드** (비밀번호가 틀렸을 때) |
| ![시계와 PRESS ANY KEY TO START 문구가 있는 화면](docs/screenshots/sddm.jpg) | ![아바타와 비밀번호 칸이 있는 로그인 카드](docs/screenshots/login.jpg) |
| **종료 / 재시작** | **설정 웹 UI** |
| ![Good work today, Sensei! 문구가 있는 종료 화면](docs/screenshots/shutdown.webp) | ![굿즈 ZIP 과 이미지를 올리는 설정 화면](docs/screenshots/web-ui.jpg) |

<sub>웹 UI 를 제외한 화면은 `./ba-theme preview` 로 만든 미리보기라 실제와 조금 다를 수 있습니다. 스크린샷 속 이미지 저작자: **BlueArchive** (© NEXON Korea Corp. & NEXON Games Co., Ltd.), 비영리, 동일 조건 변경 허락. [NOTICE.md](NOTICE.md)</sub>

## 필요한 환경

- Arch Linux, KDE Plasma 6 (Wayland), GRUB(UEFI), SDDM, `noto-fonts-cjk`, Python 3.11+
- 부팅 테마는 **mkinitcpio UKI 구성**(`/etc/mkinitcpio.d/*.preset` 의 `default_uki=`)만 지원합니다. 아니면 아무것도 바꾸지 않고 멈춥니다. GRUB, SDDM, 데스크톱은 따로 적용할 수 있습니다.
- `/boot` 에 여유 공간 약 200MB (기존 부팅 이미지 백업용)

## 사용법

```bash
./ba-theme ui        # 처음 실행하면 .venv 를 만들고 브라우저를 엽니다
```

1. **이미지 준비.** [공식 디지털 굿즈샵](https://forum.nexon.com/bluearchive/board_view?board=1044&thread=1881343)에서 ZIP 3개(**Happy 100th Day, 0.5주년, 1주년**)를 직접 받아 `이미지` 탭에 끌어다 놓습니다. 필요한 이미지만 자동으로 꺼냅니다. 굿즈 대신 원하는 그림을 칸마다 올려도 됩니다.
2. **꾸미기.** 탭마다 값을 바꾸면 미리보기에 바로 반영되고 `config.json` 에 저장됩니다.
3. **적용.** `적용` 탭에서 항목을 고릅니다. 암호 창은 시스템 파일을 바꿀 때만 뜹니다.

터미널로도 할 수 있습니다.

```bash
./ba-theme import ~/Downloads/*.zip            # 굿즈 ZIP 가져오기
./ba-theme image grub_bg ~/Pictures/my.png     # 이미지 한 장만 바꾸기
./ba-theme status                              # 빠진 이미지 확인
./ba-theme fields grub                         # 바꿀 수 있는 항목과 범위
./ba-theme set grub.accent=#ff5c96 boot.hop=10 # 값 바꾸기
./ba-theme preview                             # 미리보기 이미지 저장
./ba-theme apply --dry-run                     # 바뀔 설정 파일만 보기
./ba-theme apply --components grub,sddm        # 일부만 적용
./ba-theme uninstall                           # 설치 전 설정으로 복원
./scripts/setup-korean-input.sh                # 한글 입력 (선택)
```

## AI 에이전트로 쓰기

Claude Code 를 이 폴더에서 실행하고 평소 말로 요청하면 됩니다. 예: "GRUB 강조색을 분홍으로 바꾸고 미리보기 보여줘"

- [ba-theme-setup](skills/ba-theme-setup/SKILL.md): 설치, 적용, 문제 해결, 복구 절차
- [ba-theme-customize](skills/ba-theme-customize/SKILL.md): 원하는 디자인을 묻고 설정값으로 옮기는 법
- [ba-theme-agent-workflow](skills/ba-theme-agent-workflow/SKILL.md): 에이전트가 스스로 수정, 검증, 적용하는 순서와 안전 규칙

요청 예시와 다른 에이전트에서 쓰는 법은 [skills/README.md](skills/README.md) 에 있습니다.

## 안전장치

- 처음 적용할 때 원래 설정을 `/var/backups/ba-theme` 에, 원래 부팅 이미지를 GRUB 의 **Arch Linux (Backup: before theme)** 항목으로 남깁니다. 이 백업 이미지는 당시 커널용이라 커널을 업데이트하면 제대로 동작하지 않을 수 있습니다.
- 바꾸는 파일을 매번 따로 보관하고, 중간에 실패하면 자동으로 되돌립니다.
- 새 부팅 이미지는 테마 파일과 커널 옵션이 제대로 들어갔는지 풀어서 확인합니다.
- `uninstall` 은 GRUB, mkinitcpio, 커널 옵션 파일을 **첫 설치 전 내용으로 통째로** 되돌립니다. 그 뒤에 직접 고친 내용은 `/var/backups/ba-theme/before-uninstall-*` 에 남습니다. 바탕화면, 유저 아이콘, 설치된 `plymouth` 패키지는 그대로 둡니다.
- 웹 화면은 `127.0.0.1` 에서만 열리고, 실행할 때마다 바뀌는 토큰이 있어야 동작합니다.

## 구조

```
ba-theme               실행 파일 (.venv 준비 → CLI)
batheme/config.py      설정 항목, 기본값, 검증, 이미지 슬롯  ← 항목을 추가하면 UI 에 자동 표시
batheme/assets.py      이미지 업로드, 굿즈 ZIP 가져오기
batheme/build.py       설정 + 이미지 → build/ 테마 생성, 미리보기
batheme/server.py web/ 로컬 웹 UI
batheme/desktop.py     KDE 사용자 설정 (root 불필요)
system/apply.py        시스템 적용, 복구, 제거 (root, 표준 라이브러리만 사용)
themes/                GRUB, Plymouth, SDDM, 스플래시 템플릿
scripts/               한글 입력 설정
skills/                에이전트용 스킬 문서 (.claude/skills 에서 링크)
docs/screenshots/      README 스크린샷
tests/                 단위 테스트, QEMU 부팅 테스트
```

`assets/user/`, `config.json`, `build/`, `*.zip` 은 `.gitignore` 에 들어 있어 커밋되지 않습니다.

## 테스트

```bash
.venv/bin/python -m unittest tests.test_batheme          # 이미지, root 불필요
./ba-theme build --components grub,boot && python3 tests/vm_boot.py   # 실제 커널로 QEMU 부팅, 스크린샷 저장
```

`vm_boot.py` 는 KVM 과 `plymouth` 가 필요하고, QEMU 는 설치하지 않고 `.cache/` 에만 받습니다.

## 개발하며 겪은 함정

- GRUB 테마 좌표는 정수 % 만 됩니다. `54.7%` 가 하나라도 있으면 테마 전체가 무시되어 `54%+13` 처럼 씁니다.
- UKI 는 GRUB 의 `GRUB_CMDLINE_LINUX_DEFAULT` 를 쓰지 않습니다. 커널 옵션은 `/etc/kernel/cmdline` 에서 바꿉니다.
- 시리얼 콘솔이 켜져 있으면 Plymouth 는 텍스트 모드로 빠집니다 (`plymouth.ignore-serial-consoles`).
- KWin 은 `kwriteconfig6 --notify` 로 써야 입력기와 키보드 설정을 바로 다시 읽습니다.

## 라이선스

코드는 [MIT](LICENSE) 입니다. 블루 아카이브 이미지에는 MIT 가 적용되지 않으며, 조건은 [NOTICE.md](NOTICE.md) 를 참고하세요.
