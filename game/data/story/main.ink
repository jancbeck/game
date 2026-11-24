// The story of the game. One file per person, included below; the knots are entry points:
//   talk_<npc id>   the conversation with that person (data/npcs/<id>.json)
//   look_<hotspot>  runs instead of the hotspot's static look text when the player examines it
// Compile with `python3 scripts/ink.py` after every change; the game reads main.json.
//
// Tags on a line:
//   # line:<clip id>      voices the line with the speaker's clip (assets/npcs/<speaker>/<clip id>.wav)
//   # speaker:<npc id>    who says it; without it the person you talk to speaks, and at a hotspot
//                         the line is narration. `# speaker:narrator` makes a line narration anywhere.
// A choice written \[Like this.\] is an action and is not echoed into the log as speech.
//
// Variables are the quest state: they are saved, shown in the F1 panel, and readable from the
// game as main.quest.get_flag("name").

VAR met_marl = false
VAR bell_looked = false
// Quest "The rider nobody rang for" (quest.ink). rider: 0 not started, 1 asked by Marl,
// 2 seal found, 3 linen found, 4 Hedda confessed, 5 letter taken, 6 told Marl.
VAR rider = 0
VAR seal_found = false
VAR rag_found = false
VAR marl_knows_hedda = false
VAR letter_outcome = ""

-> END

INCLUDE marl.ink
INCLUDE hedda.ink
INCLUDE quest.ink

// The game binds these (scripts/story.gd). The bodies are for testing in Inky.
EXTERNAL give_item(item)
EXTERNAL take_item(item)
EXTERNAL has_item(item)
EXTERNAL set_flag(name, value)
EXTERNAL get_flag(name)
EXTERNAL play_line(speaker, clip)

=== function give_item(item) ===
~ return
=== function take_item(item) ===
~ return
=== function has_item(item) ===
~ return false
=== function set_flag(name, value) ===
~ return
=== function get_flag(name) ===
~ return false
=== function play_line(speaker, clip) ===
~ return
