// "The rider nobody rang for": the clues at the stable, the bell and the stair to the north-west tower.
// Marl starts it (marl_offer); Hedda confesses (hedda_confess); Marl ends it (marl_finale).

=== look_stable ===
{ rider == 0: Two stalls under a lean-to against the east wall, hay in the loft over the mangers, oat bin with a stone on the lid against rats. Two horses in tonight: the old bay, and a grey mare you have not seen before. -> END }
{ seal_found: The grey mare has her head in the manger. The courier's saddle is still on her, the bags hanging empty. -> END }
A grey mare stands in the second stall, lathered to the hocks, steam rising off her in the cold. A courier's saddle, the bags empty. In the straw under the stirrup, something small and red.
+ [\[Pick it up.\]]
    ~ seal_found = true
    ~ give_item("broken_seal")
    ~ rider = 2
    Half a wax seal, broken clean. A tower over three wavy lines. Someone opened a letter here, or wanted it to look that way.
    -> END
+ [\[Leave it.\]] -> END

=== look_bell ===
~ bell_looked = true
{ rider == 0 or rag_found: A bronze bell no bigger than a helmet, on a bracket above the watch shelter. The rope comes down through the roof boards to a knot at shoulder height. Once for a rider, twice for trouble. -> END }
A bronze bell no bigger than a helmet. The rope no longer hangs to the knot at shoulder height: somebody has hitched it up to the bracket with a strip of cloth, well out of reach.
+ [\[Untie it.\]]
    ~ rag_found = true
    ~ give_item("greasy_rag")
    { rider < 3:
        ~ rider = 3
    }
    A strip of linen, stiff with old fat and smelling of onions. Kitchen linen. The rope drops back to its knot.
    -> END
+ [\[Leave it.\]] -> END

=== look_cookhouse ===
{ rider != 4: A lean-to against the north-west tower: oven in front, hearth at the back under a stone hood. Beside it a stair climbs to the tower door. -> END }
Beside the cookhouse a stair climbs to the north-west tower door. Up in the timber watch hood, out of the rain, a young man sleeps in his wet cloak with a satchel under his head.
+ [\[Climb up and ease the letter out of the satchel.\]]
    ~ give_item("letter")
    ~ rider = 5
    A folded letter, its seal already broken: a tower over three wavy lines. You slide it into your coat. Tam sleeps on.
    -> END
+ [\[Let him sleep.\]] -> END
