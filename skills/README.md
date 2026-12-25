# 에이전트용 스킬 문서

Claude Code 같은 코딩 에이전트가 이 프로젝트를 다룰 때 읽는 문서입니다. 사람이 절차서로 읽어도 됩니다.

| 스킬 | 언제 쓰나 |
|---|---|
| [ba-theme-setup](ba-theme-setup/SKILL.md) | 처음 설치, 적용, 확인, 복구, 제거 |
| [ba-theme-customize](ba-theme-customize/SKILL.md) | 사용자에게 원하는 디자인을 묻고 설정값으로 옮기기 |
| [ba-theme-agent-workflow](ba-theme-agent-workflow/SKILL.md) | 에이전트가 스스로 수정, 검증, 적용하는 순서와 지켜야 할 선 |

## 쓰는 법

- **이 폴더에서 Claude Code 실행:** `.claude/skills/` 에 링크가 있어 따로 설치할 것이 없습니다. `/ba-theme-setup` 처럼 부르거나 평소 말로 요청하면 됩니다.
- **다른 폴더에서도 쓰기:** `ln -s "$PWD"/skills/ba-theme-* ~/.claude/skills/`
- **다른 에이전트:** 해당 `SKILL.md` 를 읽으라고 지시하세요.

## 요청 예시

```
이 노트북에 테마 설치해줘. 굿즈 ZIP은 ~/Downloads 에 받아뒀어.
GRUB 메뉴를 가운데로 옮기고 강조색은 분홍으로, 적용 전에 미리보기 보여줘.
~/Pictures/my.png 를 로그인 배경으로 바꿔줘. 얼굴이 카드에 안 가리게.
부팅 문구를 전부 영어로 바꾸고 로그인 화면만 적용해줘.
원래대로 되돌려줘.
```

"어디를(GRUB / 부팅 / 로그인 / 바탕화면) + 무엇을(그림 / 문구 / 색 / 위치) + 적용까지 할지 미리보기만 할지"를 함께 말하면 되묻는 일이 줄어듭니다.
