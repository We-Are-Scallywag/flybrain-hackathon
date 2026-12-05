----------------------------- MODULE Enrollment -----------------------------
EXTENDS Integers, Sequences, FiniteSets
CONSTANT Horizon
VARIABLES history, count, recent, published
vars == <<history, count, recent, published>>
Init == /\ history = <<>> /\ count = 0 /\ recent = 0 /\ published = -1
Target == /\ history' = Append(history, "target") /\ count' = count + 1
          /\ recent' = Len(history') /\ UNCHANGED published
Decoy == /\ history' = Append(history, "decoy") /\ UNCHANGED <<count, recent, published>>
Close == /\ history' = Append(history, "close") /\ published' = count
         /\ count' = 0 /\ UNCHANGED recent
Next == IF Len(history) < Horizon THEN Target \/ Decoy \/ Close ELSE UNCHANGED vars
Spec == Init /\ [][Next]_vars
Indices(kind, endAt) == {i \in 1..endAt : history[i] = kind}
Last(s) == CHOOSE m \in s \cup {0} : \A n \in s : m >= n
CountBefore(endAt) == Cardinality({i \in Indices("target", endAt) :
                                  i > Last(Indices("close", endAt))})
CurrentWindow == count = CountBefore(Len(history))
LatestTarget == recent = Last(Indices("target", Len(history)))
LastClosed == LET last == Last(Indices("close", Len(history)))
              IN published = IF last = 0 THEN -1 ELSE CountBefore(last - 1)
=============================================================================
