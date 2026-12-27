-- The Lean side of `compare.py`. It answers each line of standard input with one line.
--   D word                                  what `ext_decode` gives, or `-` outside the subset
--   X pc word address double x1 ... x31     the effects of one `try_step`, separated by `;`
import LeanRV64DExecutable
import LeanRV64DExecutable.Step
import Sail.Sail

open LeanRV64DExecutable LeanRV64DExecutable.Functions
open Register
open Sail Sail.ArchSem

abbrev Machine := ArchSemSeqM exception

def reg : regidx → String
  | .Regidx r => toString r.toNat

def width : Int → String
  | 1 => "byte" | 2 => "half" | 4 => "word" | 8 => "double" | _ => "?"

def mulOp : mul_op → String
  | ⟨.Low, .Signed, .Signed⟩ => "low_signed"
  | ⟨.High, .Signed, .Signed⟩ => "high_signed"
  | ⟨.High, .Signed, .Unsigned⟩ => "high_mixed"
  | ⟨.High, .Unsigned, .Unsigned⟩ => "high_unsigned"
  | _ => "?"

-- The last part of a derived `Repr`, which is the constructor's name
def op [Repr α] (x : α) : String := (((reprStr x).splitOn ".").getLast!)

def shown (i : instruction) : String :=
  let line := fun (parts : List String) => " ".intercalate parts
  let n := fun {k : Nat} (b : BitVec k) => toString b.toNat
  match i with
  | .UTYPE (imm, rd, o) => line ["UTYPE", n imm, reg rd, op o]
  | .JAL (imm, rd) => line ["JAL", n imm, reg rd]
  | .JALR (imm, rs1, rd) => line ["JALR", n imm, reg rs1, reg rd]
  | .BTYPE (imm, rs2, rs1, o) => line ["BTYPE", n imm, reg rs2, reg rs1, op o]
  | .ITYPE (imm, rs1, rd, o) => line ["ITYPE", n imm, reg rs1, reg rd, op o]
  | .SHIFTIOP (k, rs1, rd, o) => line ["SHIFTIOP", n k, reg rs1, reg rd, op o]
  | .RTYPE (rs2, rs1, rd, o) => line ["RTYPE", reg rs2, reg rs1, reg rd, op o]
  | .LOAD (imm, rs1, rd, u, w) => line ["LOAD", n imm, reg rs1, reg rd, toString u, width w]
  | .STORE (imm, rs2, rs1, w) => line ["STORE", n imm, reg rs2, reg rs1, width w]
  | .ADDIW (imm, rs1, rd) => line ["ADDIW", n imm, reg rs1, reg rd]
  | .RTYPEW (rs2, rs1, rd, o) => line ["RTYPEW", reg rs2, reg rs1, reg rd, op o]
  | .SHIFTIWOP (k, rs1, rd, o) => line ["SHIFTIWOP", n k, reg rs1, reg rd, op o]
  | .FENCE (fm, p, s, rs, rd) => line ["FENCE", n fm, n p, n s, reg rs, reg rd]
  | .MUL (rs2, rs1, rd, o) => line ["MUL", reg rs2, reg rs1, reg rd, mulOp o]
  | .DIV (rs2, rs1, rd, u) => line ["DIV", reg rs2, reg rs1, reg rd, toString u]
  | .REM (rs2, rs1, rd, u) => line ["REM", reg rs2, reg rs1, reg rd, toString u]
  | .MULW (rs2, rs1, rd) => line ["MULW", reg rs2, reg rs1, reg rd]
  | .DIVW (rs2, rs1, rd, u) => line ["DIVW", reg rs2, reg rs1, reg rd, toString u]
  | .REMW (rs2, rs1, rd, u) => line ["REMW", reg rs2, reg rs1, reg rd, toString u]
  | _ => "-"

/-- `some k` for `xk` -/
def xIndex (r : Register) : Option Nat :=
  let s := op r
  if s.startsWith "x" then (s.drop 1).toNat? else none

def sets : barrier_kind → String
  | .Barrier_RISCV_rw_rw => "3 3" | .Barrier_RISCV_r_rw => "2 3" | .Barrier_RISCV_r_r => "2 2"
  | .Barrier_RISCV_rw_w => "3 1" | .Barrier_RISCV_w_w => "1 1" | .Barrier_RISCV_w_rw => "1 3"
  | .Barrier_RISCV_rw_r => "3 2" | .Barrier_RISCV_r_w => "2 1" | .Barrier_RISCV_w_r => "1 2"
  | _ => "?"

def integer : (r : Register) → RegisterType r → Option (BitVec 64)
  | .x1, v => some v | .x2, v => some v | .x3, v => some v | .x4, v => some v | .x5, v => some v
  | .x6, v => some v | .x7, v => some v | .x8, v => some v | .x9, v => some v | .x10, v => some v
  | .x11, v => some v | .x12, v => some v | .x13, v => some v | .x14, v => some v | .x15, v => some v
  | .x16, v => some v | .x17, v => some v | .x18, v => some v | .x19, v => some v | .x20, v => some v
  | .x21, v => some v | .x22, v => some v | .x23, v => some v | .x24, v => some v | .x25, v => some v
  | .x26, v => some v | .x27, v => some v | .x28, v => some v | .x29, v => some v | .x30, v => some v
  | .x31, v => some v
  | _, _ => none

def note (event : String) : Machine Unit :=
  modify fun s => { s with sailOutput := s.sailOutput.push event }

/-- Before the first trap, note what the AnTT model has a request for. -/
def watch : InstructionEffect → Machine Unit
  | .regRead r _ => match xIndex r with
    | some k => note s!"read_reg {k}"
    | none => pure ()
  | .regWrite .PC _ v => note s!"write_pc {v.toNat}"
  | .regWrite .nextPC _ v => note s!"write_next_pc {v.toNat}"
  | .regWrite .mcause _ _ => note "trapped"
  | .regWrite r _ v => match xIndex r, integer r v with
    | some k, some v => note s!"write_reg {k} {v.toNat}"
    | _, _ => pure ()
  | .memRead q => if ak_is_explicit q.accessKind then note s!"read_memory {q.address.toNat} {q.size}" else pure ()
  | .memWrite q v _ => note s!"write_memory {q.address.toNat} {q.size} {v.toNat}"
  | .barrier b => note s!"barrier {sets b}"
  | _ => pure ()

/-- Zero, mostly. Sail's own emulator starts the registers that reset leaves alone this way. -/
def initial (r : Register) : RegisterType r := by
  cases r <;> exact default

def interpret (watched : Bool) : SailM α → Machine α :=
  FreeM.liftM fun
    | .inl (.error e) => throw e
    | .inl (.ok (.regRead r k)) => do
      if watched then watch (.regRead r k)
      pure (((← get).regs.get? r).getD (initial r))
    | .inl (.ok q) => do
      if watched then watch q
      interpretInstructionEffect q
    | .inr n => if h : (0 : Nat) < n then pure (⟨0, h⟩ : Fin n) else throw .Unreachable

/-- Reset, which leaves the hart in Machine mode without translation. -/
def boot : SailM Unit := do
  sail_model_init ()
  init_model ""

/-- A load or store access fault names its address. -/
def stop (s : SequentialState RegisterType) : String :=
  let cause : BitVec 64 := (s.regs.get? mcause).getD 0
  let value : BitVec 64 := (s.regs.get? mtval).getD 0
  if cause.toNat ∈ [5, 7] then s!"refused {value.toNat}" else "trapped"

def answer (s : SequentialState RegisterType) (line : String) : String :=
  match (line.splitOn " ") with
  | ["D", w] =>
    match (interpret false (ext_decode (BitVec.ofNat 32 w.toNat!))).run s with
    | .ok i _ => shown i
    | .error e _ => s!"failed {e.print}"
  | "X" :: rest =>
    match rest.map String.toNat! with
    | pc :: w :: address :: double :: xs =>
      let bytes := fun (k a v : Nat) (m : Std.ExtHashMap Nat (BitVec 8)) =>
        (List.range k).foldl (fun m i => m.insert (a + i) (BitVec.ofNat 8 (v >>> (8 * i)))) m
      let turn : SailM Bool := do
        writeReg PC (BitVec.ofNat 64 pc)
        for (i, v) in xs.zipIdx.map (fun p => (p.2 + 1, p.1)) do
          wX (.Regno i) (BitVec.ofNat 64 v)
        pure true
      match (interpret false turn).run { s with mem := bytes 8 address double (bytes 4 pc w {}) } with
      | .error e _ => s!"failed {e.print}"
      | .ok _ s =>
        match (interpret true (try_step 0 false)).run { s with sailOutput := #[] } with
        | .error e _ => s!"failed {e.print}"
        | .ok _ s =>
          let events := s.sailOutput.toList
          if events.contains "trapped"
          then ";".intercalate (stop s :: events.takeWhile (· != "trapped"))
          else ";".intercalate ("retired" :: events)
    | _ => "failed input"
  | _ => "failed input"

def main : IO UInt32 := do
  match (interpret false boot).run ⟨{}, {}, (), 0, #[]⟩ with
  | .error e _ => IO.eprintln s!"boot failed: {e.print}"; return 1
  | .ok _ s =>
    let input ← IO.getStdin
    let mut line ← input.getLine
    while line != "" do
      IO.println (answer s line.trimAscii.toString)
      line ← input.getLine
    return 0
