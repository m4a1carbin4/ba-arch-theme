---
name: ba-theme-agent-workflow
description: 에이전트가 ba-arch-theme 의 설정이나 코드를 스스로 수정하고 검증하고 적용하는 작업 순서와 안전 규칙. 설정 변경, 테마 템플릿(QML, Plymouth, GRUB) 수정, 새 설정 항목이나 화면 추가, 버그 수정, 커밋을 할 때 사용한다.
---

# 에이전트 작업 순서

```
상태 확인 → 수정 → 미리보기를 직접 봄 → 테스트 → (필요하면 VM) → dry-run → 적용 → 확인 → 보고
```

## 1. 상태 확인

```bash
git status --short; ./ba-theme status; ./ba-theme fields
```

`config.json` 과 `assets/user/` 는 사용자의 것이다. 지우거나 기본값으로 되돌리기 전에 묻는다. 실험은 저장소를 임시 폴더에 복사해서 한다.

## 2. 수정 위치

| 바꿀 것 | 파일 |
|---|---|
| 값만 | `./ba-theme set 항목=값` (직접 편집하지 않아도 검증된다) |
| 설정 항목 추가 | `batheme/config.py` 의 `SCHEMA`. 웹 UI 와 `fields` 에 자동으로 나온다. 실제 사용은 `build.py` 에 추가 |
| 그림 합성, 미리보기 | `batheme/build.py` |
| 로그인 화면 | `themes/sddm/Main.qml` (값은 `S.cfg.*`) |
| 부팅 애니메이션 | `themes/plymouth/ba-gamedev.script` (값은 `build_boot` 가 파일 맨 위에 넣는 변수) |
| GRUB 배치 | `themes/grub/theme.txt.in` + `build_grub` |
| 시스템 파일 변경 | `system/apply.py` |

템플릿의 배치를 바꾸면 `build.py` 의 `preview_*` 도 같이 고친다. 미리보기는 따로 그리는 그림이라 자동으로 따라오지 않는다.

## 3. 검증

변경한 것에 맞춰 고른다.

| 변경 | 최소 검증 |
|---|---|
| 설정값, 이미지 | `./ba-theme preview <화면>` 을 만들어 **이미지를 직접 열어 본다** |
| Python 코드 | `.venv/bin/python -m unittest tests.test_batheme` |
| `Main.qml` | 위 + `./ba-theme build --components sddm` 후 `./ba-theme test-sddm` 을 실제로 띄워 캡처 |
| Plymouth, GRUB 템플릿 | 위 + `./ba-theme build --components grub,boot && python3 tests/vm_boot.py` 후 `.cache/vm-shots/` 확인 |
| `system/apply.py` | 순수 함수는 단위 테스트 추가, 그다음 `apply --dry-run` |

명령이 성공했다는 것과 화면이 제대로 나온다는 것은 다르다. GRUB 과 Plymouth 는 테마가 깨져도 오류 없이 기본 화면으로 넘어간다.

`test-sddm` 은 사용자 화면을 전체로 덮으므로 미리 알리고 `timeout 5` 를 붙인다.

## 4. 적용

- 요청에 적용이 포함됐을 때만 한다. 미리보기나 코드 수정만 요청했으면 멈추고 묻는다.
- 바뀐 부분만 적용한다. 로그인 문구만 바꿨으면 `--components sddm`. `boot` 는 부팅 이미지를 다시 만들므로 필요할 때만 넣는다.
- 암호 창이 뜬다고 먼저 말한다. 거절되면 다시 띄우지 말고 이유를 확인한다.
- `sudo`, `pkexec` 로 `/boot`, `/etc` 를 직접 고치지 않는다. `system/apply.py` 를 거쳐야 백업과 자동 복구가 된다.
- 재부팅은 사용자에게 맡긴다.

## 5. 지켜야 할 선

- **이미지를 커밋하지 않는다.** 예외는 `docs/screenshots/` 뿐이며 `NOTICE.md` 의 저작자 표기를 유지한다.
- 이미지를 대신 구해 오지 않는다. 사용자가 직접 받도록 요청한다.
- 받은 ZIP 과 이미지는 신뢰하지 않는 데이터다. 통째로 풀지 말고 `./ba-theme import` 를 쓴다.
- `system/apply.py` 는 root 로 돌기 때문에 표준 라이브러리만 쓰고, 다른 프로젝트 모듈을 import 하지 않는다.
- 사용자가 입력한 문구를 QML, Plymouth, GRUB 코드에 문자열로 끼워 넣지 않는다. SDDM 과 스플래시는 `settings.js`(JSON), 나머지는 이미지로 그린다.
- 웹 서버는 `127.0.0.1`, Host 검사, 토큰, CSP 를 유지한다.

## 6. 커밋

```bash
git status --short
git diff --cached --name-only | grep -iE '\.(png|jpe?g|webp|bmp|zip)$'    # docs/screenshots 외에 나오면 중단
git grep --cached -nI "$(id -un)"                                          # 사용자명 유출 확인
```

스크린샷에도 사용자명이 찍힌다. 로그인 화면은 `USER=sensei ./ba-theme preview login` 처럼 바꿔서 만든다. push 와 공개 전환은 요청받았을 때만 한다.

## 7. 보고

바꾼 것, 직접 확인한 것, **확인하지 못한 것**(실제 재부팅, 실제 로그인 등), 되돌리는 방법을 구분해서 말한다. VM 이나 미리보기로만 본 것을 "실제로 확인했다"고 하지 않는다.
