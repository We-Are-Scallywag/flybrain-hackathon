/-! Fly Nose steering step, same rules as `formal/tla/SurgeCast.tla` and the
`fly_nose` controller. TLC checks small constants; these proofs hold for all. -/

inductive St | surge | castL | castR | stop
  deriving DecidableEq, Repr

inductive Sig | up | down | flat | none
  deriving DecidableEq, Repr

inductive Cmd | kwkF | kvtL | kvtR | kbalance
  deriving DecidableEq, Repr

def cmdOf : St → Cmd
  | .surge => .kwkF
  | .castL => .kvtL
  | .castR => .kvtR
  | .stop  => .kbalance

structure Ctl where
  state : St
  ticks : Nat
  castTicks : Nat

def nextTicks (timeout ticks : Nat) : Sig → Nat
  | .none => min (ticks + 1) timeout
  | _     => 0

def nextState (timeout castMax : Nat) (c : Ctl) (sig : Sig) : St :=
  let t := nextTicks timeout c.ticks sig
  if t ≥ timeout then .stop
  else if sig = .up then .surge
  else match c.state with
    | .surge => if sig = .down then .castL else .surge
    | .stop => .surge
    | .castL => if c.castTicks + 1 ≥ castMax then .castR else .castL
    | .castR => if c.castTicks + 1 ≥ castMax then .castL else .castR

def step (timeout castMax : Nat) (c : Ctl) (sig : Sig) : Ctl × Cmd :=
  let ns := nextState timeout castMax c sig
  let nc := if ns = c.state ∧ (ns = .castL ∨ ns = .castR) then c.castTicks + 1 else 0
  (⟨ns, nextTicks timeout c.ticks sig, nc⟩, cmdOf ns)

/-- Lost signal for `timeout` ticks always yields stop and the rest command. -/
theorem stop_on_timeout (timeout castMax : Nat) (c : Ctl) (sig : Sig)
    (h : nextTicks timeout c.ticks sig ≥ timeout) :
    (step timeout castMax c sig).1.state = .stop ∧
    (step timeout castMax c sig).2 = .kbalance := by
  simp [step, nextState, h, cmdOf]

/-- The emitted command always matches the new state. -/
theorem cmd_matches (timeout castMax : Nat) (c : Ctl) (sig : Sig) :
    (step timeout castMax c sig).2 = cmdOf (step timeout castMax c sig).1.state := by
  simp [step]

/-- Ticks since signal never exceed the timeout. -/
theorem ticks_bounded (timeout castMax : Nat) (c : Ctl) (sig : Sig)
    (h : c.ticks ≤ timeout) : (step timeout castMax c sig).1.ticks ≤ timeout := by
  cases sig <;> simp [step, nextTicks] <;> omega

/-- A cast never stays on one side for `castMax` ticks or more. -/
theorem cast_bounded (timeout castMax : Nat) (c : Ctl) (sig : Sig)
    (hpos : 0 < castMax) :
    (step timeout castMax c sig).1.castTicks < castMax := by
  simp only [step]
  cases hs : c.state <;> cases sig <;>
    simp only [nextState, nextTicks, hs] <;>
    (repeat' split) <;> simp_all <;> omega

/-- A rising signal always surges unless the timeout fires (it cannot: up resets ticks). -/
theorem up_means_surge (timeout castMax : Nat) (c : Ctl) (hpos : 0 < timeout) :
    (step timeout castMax c .up).1.state = .surge := by
  simp [step, nextState, nextTicks]
  omega
