---
name: ba-theme-setup
description: ba-arch-theme 를 Arch Linux + KDE 에 설치, 적용, 확인, 복구, 제거하는 실제 절차. 사용자가 테마 설치, 굿즈 이미지 등록, 시스템 적용, 부팅 문제 해결, 원상 복구, 한글 입력 설정을 요청할 때 사용한다.
---

# 설치와 적용 절차

모든 명령은 저장소 루트에서 실행한다. `./ba-theme` 는 처음 실행할 때 `.venv` 를 만든다.

## 1. 환경 확인 (읽기 전용)

```bash
echo "$XDG_CURRENT_DESKTOP $XDG_SESSION_TYPE"          # KDE wayland
pacman -Q grub sddm plasma-desktop noto-fonts-cjk
systemctl is-enabled sddm
grep -E '^(PRESETS|[a-z]+_uki)=' /etc/mkinitcpio.d/*.preset
```

- `default_uki=` 가 없으면 부팅 테마(`boot`)는 지원하지 않는다. 나머지는 `--components grub,sddm,desktop` 으로 진행한다. 부팅 구성을 UKI 로 바꾸는 것은 별도 작업이므로 사용자가 요청할 때만 한다.
- `bootctl status` 의 `Current Boot Loader` 가 GRUB 인지 확인한다. 패키지만 있고 다른 부트로더로 부팅 중일 수 있다.
- `/boot` 여유 공간은 약 200MB 필요하다.

## 2. 이미지 등록

이미지는 저장소에 없다. **사용자가 직접** [공식 굿즈샵](https://forum.nexon.com/bluearchive/board_view?board=1044&thread=1881343)에서 받아야 한다. 필요한 팩은 Happy 100th Day, 0.5주년, 1주년이다.

```bash
./ba-theme import ~/Downloads/*.zip         # 필요한 그림만 꺼낸다. 관계없는 ZIP 은 건너뛴다
./ba-theme image sddm_bg ~/Pictures/x.png   # 원하는 그림을 직접 지정
./ba-theme status                           # 8칸이 모두 OK 인지 확인
```

## 3. 미리보기

```bash
./ba-theme ui          # 사람이 직접 조정
./ba-theme preview     # .cache/preview/ 에 이미지 저장
```

## 4. 적용

```bash
./ba-theme apply --dry-run     # 바뀔 시스템 설정 파일의 diff
./ba-theme apply               # 전체. 일부만: --components grub,sddm
```

`grub`, `boot`, `sddm` 은 polkit 암호 창이 뜬다. 뜨기 전에 사용자에게 알린다. 암호를 채팅으로 받지 않는다.

`boot` 는 부팅 이미지를 다시 빌드한다. 성공하면 `적용 완료:` 가 나오고 종료 코드는 0 이다. `실패: 이전 상태로 되돌립니다` 가 나오면 자동 복구된 것이므로 그 위의 오류부터 해결한다.

## 5. 확인

재부팅은 사용자가 한다. 확인할 화면은 종료 문구 → GRUB → 부팅 → 로그인 → 로그인 직후 스플래시 → 바탕화면, 잠금화면이다. 재부팅 전에 확인하려면 다음을 쓴다.

```bash
./ba-theme build --components grub,boot && python3 tests/vm_boot.py   # QEMU 로 GRUB, 부팅 화면
./ba-theme build --components sddm && ./ba-theme test-sddm            # 로그인 화면 (전체 화면으로 뜸)
```

## 문제 해결

| 증상 | 조치 |
|---|---|
| 부팅 안 됨 | GRUB 에서 **Arch Linux (Backup: before theme)** 선택. 첫 적용 당시 커널용이라 커널 업데이트 뒤에는 안 될 수 있다 |
| 위 항목도 안 됨 | Arch USB 로 부팅 → 루트와 `/boot` 마운트 → `arch-chroot` → `/var/backups/ba-theme` 의 파일을 원래 위치에 복사 → `mkinitcpio -P` |
| GRUB 이 기본 화면 | 테마 해석 실패. `theme.txt` 에 소수점 % 좌표가 있는지 확인 |
| 부팅 중 글자만 나옴 | `cat /proc/consoles` 에 `ttyS*` 가 있으면 `/etc/kernel/cmdline` 에 `plymouth.ignore-serial-consoles` 를 추가하고 다시 적용 |
| 커널 옵션이 안 먹음 | UKI 는 `/etc/default/grub` 이 아니라 `/etc/kernel/cmdline` 을 쓴다 |
| 로그인 화면이 그대로 | `/etc/sddm.conf` 의 `[Theme] Current=` 가 `/etc/sddm.conf.d/` 보다 우선한다 |

## 되돌리기

```bash
./ba-theme uninstall
```

GRUB, mkinitcpio, 커널 옵션 파일을 **첫 적용 전 내용으로 통째로** 되돌린다. 그 뒤에 직접 고친 설정이 있으면 사라지므로 먼저 `/var/backups/ba-theme` 와 비교해 사용자에게 알린다. 직전 상태는 `before-uninstall-*` 에 남는다.

## 한글 입력 (선택)

`./scripts/setup-korean-input.sh` 는 Fcitx5 를 설치하고 오른쪽 Alt 를 한/영 키로 바꾼다. 테마와 별개이므로 사용자가 원할 때만 실행한다. 끝나면 `gksrmf` 를 쳐서 `한글` 이 나오는지 확인을 부탁한다.
