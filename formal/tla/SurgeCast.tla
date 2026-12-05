---------------------------- MODULE SurgeCast ----------------------------
\* Steering state machine for Fly Nose. Mirrors fly_nose controller `next`.
\* The environment picks what the nose senses each tick; the controller reacts.
EXTENDS Naturals

CONSTANTS TIMEOUT, CAST_MAX

States   == {"SURGE", "CAST_LEFT", "CAST_RIGHT", "STOP"}
Commands == {"kwkF", "kvtL", "kvtR", "kbalance"}
Signals  == {"up", "down", "flat", "none"}

VARIABLES state, cmd, ticks, castTicks, sig

vars == <<state, cmd, ticks, castTicks, sig>>

CmdOf(s) == CASE s = "SURGE"      -> "kwkF"
              [] s = "CAST_LEFT"  -> "kvtL"
              [] s = "CAST_RIGHT" -> "kvtR"
              [] s = "STOP"       -> "kbalance"

Init == /\ state = "STOP"
        /\ cmd = "kbalance"
        /\ ticks = TIMEOUT
        /\ castTicks = 0
        /\ sig \in Signals

Min(a, b) == IF a < b THEN a ELSE b

\* One controller tick given the signal sensed this tick (sig), then the
\* environment chooses the next signal.
Step ==
  LET t  == IF sig = "none" THEN Min(ticks + 1, TIMEOUT) ELSE 0
      ns == IF t >= TIMEOUT THEN "STOP"
            ELSE IF sig = "up" THEN "SURGE"
            ELSE IF state = "SURGE" THEN (IF sig = "down" THEN "CAST_LEFT" ELSE "SURGE")
            ELSE IF state = "STOP" THEN "SURGE"
            ELSE IF castTicks + 1 >= CAST_MAX
                 THEN (IF state = "CAST_LEFT" THEN "CAST_RIGHT" ELSE "CAST_LEFT")
            ELSE state
      nc == IF ns = state /\ ns \in {"CAST_LEFT", "CAST_RIGHT"} THEN castTicks + 1 ELSE 0
  IN /\ ticks' = t
     /\ state' = ns
     /\ cmd' = CmdOf(ns)
     /\ castTicks' = nc
     /\ sig' \in Signals

Spec == Init /\ [][Step]_vars /\ WF_vars(Step)

TypeOK == /\ state \in States
          /\ cmd \in Commands
          /\ ticks \in 0..TIMEOUT
          /\ castTicks \in 0..CAST_MAX

\* Safety: lost signal for TIMEOUT ticks means the dog is stopped.
StopOnTimeout == ticks >= TIMEOUT => (state = "STOP" /\ cmd = "kbalance")

\* Safety: the command always matches the state (no stale walk command).
CmdMatches == cmd = CmdOf(state)

\* Safety: a cast never runs past CAST_MAX ticks on one side.
CastBounded == castTicks < CAST_MAX

\* Liveness: if the signal is gone for good, the dog ends up stopped for good.
LostMeansStop == (<>[](sig = "none")) => <>[](state = "STOP")

\* Liveness: a rising signal always produces a surge on the next tick.
UpMeansSurge == [][(sig = "up") => (state' = "SURGE")]_vars
=============================================================================
