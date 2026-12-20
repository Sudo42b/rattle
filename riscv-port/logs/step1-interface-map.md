# 1.6 x86 모델과 sail rv64 Lean 모델의 인터페이스 대조

근거는 `specs/00-facts.md` 0.3(x86)과 `logs/step1-structure.md`(rv64)다. "같다/다르다"는 정의를 나란히 놓고 확인한 것만 적었다.

| 항목 | x86 모델 (`x86-model/x86/lean/X86`) | sail rv64 (`Lean_RV64D_executable`) | 대조 결과 |
|---|---|---|---|
| 명령어 의미의 형태 | `Prog`: `ret`, `exit`, `ask (q : Req) (k : q.Ans → Prog α)` (`Machine/Prog.lean` 44~47행) | `FreeM`: `pure`, `impure (call : Eff) (cont : Effect.ret call → FreeM Eff α)` (`S/ArchSem.lean` 131~134행) | 둘 다 "요청과, 답마다의 이어지는 계산"으로 된 free monad다. x86에는 `exit` 생성자가 따로 있고, sail은 오류를 `Except`로 효과 안에 넣는다 |
| 답의 타입 | `Req.Ans : Req → Type` (`Machine/Request.lean` 95행) | `InstructionEffect.ret`, `FinChoice.ret` (`S/ArchSem.lean` 118행, 174행) | 같은 방식(요청마다 답 타입을 계산) |
| 레지스터 | `Isa`의 인자와 결과 (`CpuModel → Regs → EntryPoint → Prog Regs`, `Machine/Processor.lean` 26행). 요청이 아니다 | `regRead`, `regWrite` 효과 (`S/ArchSem.lean` 282~290행) | **다르다.** x86은 레지스터를 값으로 넘기고, sail은 레지스터 접근을 요청으로 만든다 |
| 메모리 | `fetch`, `load`, `store`, `rmw` 요청 (`Request.lean` 80~84행) | `memRead`, `memWrite`, `memWriteAnnounce` 효과 | 둘 다 요청이다. 원자 read-modify-write: x86은 `rmw` 요청 하나, sail 효과 목록에는 `rmw`가 없다 (AMO가 어떻게 표현되는지는 **미확인**, 확인 방법: `G/ZaamoInsts.lean`의 `execute` 절 정독) |
| 주소 변환 | `translate`, `translatePhysical`, `changeTlb` 요청 | `translationStart`, `translationEnd`, `tlbOp` 효과. 이 모델의 `Arch`에서 `trans_start`, `trans_end`, `tlbi`는 `Unit` (`G/Defs.lean` 1898~1901행) | 페이지 테이블 워크가 Sail 코드 안에서 `memRead`로 이루어지는지는 **미확인** (확인 방법: `G/VmemPtw.lean` 정독) |
| 메모리 순서 | `fence` 요청, x86-TSO 정리 (`x86/README.md` 31행) | `barrier` 효과 (`barrier_kind`) | sail Lean 출력에 메모리 순서 정리는 없다 (lean-sail `S/` 파일 목록 `ArchSem`, `ArchSemSequential`, `Attr`, `BitVec`, `Common`, `ConcurrencyInterfaceV1`, `IntRange`, `Sail`에 해당 이름 없음) |
| 비결정 | `any (bound)`, `choice` 요청 | `FinChoice` (`choose_fin`) | 둘 다 있다 |
| 진입점 | `EntryPoint` (`instruction`, `exception`, `accepted ...`) (`Isa.lean`) | `try_step`, `loop` (`G/Step.lean`) | x86은 진입점마다 의미를 주고, sail은 한 스텝 함수 안에서 인터럽트·명령어를 처리한다 |
| 디코더·인코더 | `decodeBytes`와 인코더, 정리 `EncodePortablyDecodes` 등 증명됨 (`x86/docs/THEOREMS.md`, `x86/README.md` 43~44행) | `encdec_backwards`, `encdec_forwards` 정의만 있음. 정리 없음. 증명용 판은 `noncomputable` | 2단계 2.6에서 새로 증명해야 한다 |
| 부동소수점 | 모델 안에 있음. 백엔드가 `RattleIeee`와 연결 (`refinement/model/README.md`) | executable 판은 `panic`, 증명용 판은 `axiom` | **rv64 쪽에 내용이 없다** |
| 모델 전체 정리 | `RunsAreEx86`, `MemoryIsEx86`, `Ex86IsTso`, `InterpreterExact` 등 | 없음 | 2단계 범위 결정 필요 |

## 2단계 spec에 반영할 사실

1. 효과 구조는 같은 계열(free monad)이라 요청 단위 대응은 가능하다. 레지스터를 값으로 다룰지 요청으로 다룰지는 하나로 정해야 한다.
2. F·D와 LR/SC는 sail Lean 출력만으로는 의미가 없다. 2.4 `Subset`에서 제외하거나, 의미를 따로 채워야 한다.
3. 디코더·인코더 정리는 처음부터 증명해야 한다.
