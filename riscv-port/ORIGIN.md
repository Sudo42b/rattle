# 외부 출처

이 브랜치(`rv64-embedded`)가 가져오거나 참고하는 외부 저장소다. 조회일: 2026-12-26.

## 가져온 것

| 저장소 | 브랜치 / 커밋 | 방법 | 라이선스 |
|---|---|---|---|
| https://github.com/apullin/rattle | `rv32` / `5128fb22ad481580bb0fca2a0b0e7d57f088f0f4` | `git merge --no-ff`. 원 커밋과 작성자를 유지 | 저장소 루트 `LICENSE` (업스트림과 같은 Apache-2.0). `rattle/rv32im`, `rattle/embedded`에 별도 라이선스 표기 없음 |

## 참고만 하는 것 (코드를 가져오지 않음)

| 저장소 | 브랜치 / 커밋 | 용도 | 비고 |
|---|---|---|---|
| https://github.com/SmitVadodariya/rattle | `universal/rv64-typed-port` / `bdbccd7e64` | RV64 LP64D ABI 테스트 사례 | Linux 대상, 기계 검증된 증명 없음 (`universal/ports/rv64/README.md`) |
| https://github.com/mingyang91/rcore-rattle-sail | `6bfa6b3` | sail-riscv → Lean 4.35.0 → AnTT 번역의 버전 조합 | 자체 코드 라이선스 없음, 의존하는 lean-sail도 라이선스 없음 (`NOTICE.md`). 코드 복사 금지 |

rcore-rattle-sail이 `versions.sh`에 적은 조합: sail-riscv `23337e32c831e3cb569f5c3ffd7e3bfea1c62524` (0.17.1), Sail `e2275f8877e82c6d9ca1039d8ee1559603ea80a7`, lean-sail `e4745c82fe329f162700020dcd31da6b342473b9` (v10), Lean 4.35.0. 이 조합이 이 저장소의 2단계에서 동작하는지는 **미확인**이다.
