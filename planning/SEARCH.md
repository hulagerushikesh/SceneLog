# Searching the diary in plain words (29 December 2026)

Type "white van after 3" at the top of the diary and press Search. Built and tried on
localhost. It makes the diary easier to use. It does not make it more accurate: a line
that is missing or has the wrong colour in the diary is missing or wrong here too.

## How it works

- The words are turned into the diary's own filters (camera, day, time, what happened,
  kind, colour), so everyone sees how the search was understood and can change it.
- It is a fixed list of words, read on this Mac. No language model, nothing sent out,
  and what was typed is not kept.
- Longer words with a small spelling mistake are still understood ("whte vehicals aftr 3").
- "3" means the 3 there is video of. With video of both or neither, it is 3 in the
  afternoon and 9 in the morning.
- "Longest", "shortest", "first", "last", "the last 3" and "longer than 10 minutes" pick
  among the lines that fit. Stays as long as each other are shown together. If a vehicle's
  coming or going was not seen, its stay is at least as long as what was seen, so it counts
  for "longer than" and "longest" but not for "less than" and "shortest".
- If the same search finds something on other days or cameras, those are offered below.

## What it says instead of guessing

- **A van is not its own kind.** The diary writes a van down as a car or a truck, so both
  are shown, and the page says so.
- A word it does not know is named and left out. That matters most for words such as
  "not" and "except": "cars except red" shows the red ones, and says that "except" was
  left out.
- Colours it cannot tell (yellow, green, brown) and kinds it does not know (rickshaw,
  tractor, box) are named too.
- A gate camera notes what goes in and out, not how long it stays. Asked for the longest
  stay there, the page says so.
- When a colour is asked for, vehicles whose colour is not clear can be added with one press.
- A time there is no video of is said, not shown as "nothing happened".

## What was checked

- 24 searches on the owner's four diary days (95 lines). Each time the page showed as many
  lines as the search had counted, by two separate pieces of code. Counts by kind and
  colour were also compared with the diary itself.
- 30 sentences written after the rules, by the same hand, so not an independent test. They
  showed five gaps, now fixed: "two wheelers", "four wheelers", "three thirty", "4 o clock",
  and "came at 3 and left at 4", where the second half had been dropped without a word.
- 18 searches on each of the four days (72 in all) after "longest", "last" and "longer than"
  were added. The page and the search agreed on the number of lines in all 72. They also
  showed one false answer, now fixed: "longest" at the gate said that no vehicle was seen.
- It has not been tried by anyone else yet.

Not there yet: "not" and "except", "in the last hour", and words in Hindi or Marathi.
