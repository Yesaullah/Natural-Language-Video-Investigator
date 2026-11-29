# O9: AI check of the demo answers

**AI check, not independent. Audio not heard.** Written 2026-11-29 by an AI session that had
already seen the question list, windows, badges and aggregate dev scores. It is not a human
judgment and not an evaluation: the questions are demo examples, many written by AI.

Judged: the rank-one window of the frozen `candidate` for the 30 rehearsal questions
(`results/demo-rehearsal/rehearsal-2026-11-29.json`, first pass). Evidence: frames sampled from
the playback copies and the automatic transcript. Rules written beforehand: `convention.md`.

## Counts (original 30 questions)

| group | questions | correct | partly correct | wrong | correctly weak | false confident |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| all 30 | 30 | 7 | 8 | 8 | 6 | 1 |
| four videos not used in design | 20 | 3 | 4 | 8 | 4 | 1 |
| two videos used in design (not evidence) | 10 | 4 | 4 | 0 | 2 | 0 |
| badge: strong | 6 | 2 | 4 | 0 | 0 | 0 |
| badge: possible | 8 | 3 | 3 | 1 | 0 | 1 |
| badge: weak | 16 | 2 | 1 | 7 | 6 | 0 |
| route: visual | 11 | 2 | 2 | 4 | 2 | 1 |
| route: mixed | 1 | 0 | 0 | 1 | 0 | 0 |
| route: spoken | 18 | 5 | 6 | 3 | 4 | 0 |

## What to keep in mind

- Of the 23 questions with an answer in the video: 7 correct, 8 partly correct, 8 wrong.
- On the four videos not used in design (15 with an answer): 3 correct, 4 partly correct, 8 wrong.
- All 6 strong badges are on the two design videos. **There is no evidence here about how
  reliable a strong badge is on a new video.**
- Questions routed to frames (11): 2 correct, 2 partly correct, 4 wrong, 2 correctly weak,
  1 false confident.
- `mx-09` question 3 was planned as a picture question and routed to speech. That is a routing
  failure as well as a retrieval failure.
- Several short speech windows end before the answer or hold only its start (`sp-01` question 2,
  `sp-07` questions 1, 2 and 3); `mx-09` question 1 starts just after the name.
- Frames are sampled, so an action shorter than the sampling step can be missed.

## Replacement

`ac-03` question 4 asked about cutting a cheese; the video shows none. The original stays on
record below as false confident. The replacement is a separate row, not counted in the 30:
correct, badge weak. See `replacements.md`, `replacement-search.json` and
`replacement-badge.json` (a second identical search, run only to read the badge).

## All rows

| set | video | # | question | route | window (s) | badge | verdict | evidence |
| --- | --- | ---: | --- | --- | --- | --- | --- | --- |
| original | ac-03-lacemaking | 1 | When does she adjust the wooden bobbins wound with silver thread? | visual | 126.0-134.0 | possible | partly correct | Pins at 126-128; bobbins move only about 129-130, hand at 134, static 131-133. Sustained bobbin work about 135-246. Thread looks white. |
| original | ac-03-lacemaking | 2 | When does she hold up a piece of cream-coloured lace? | visual | 330.0-338.0 | possible | correct | Cream-coloured lace held up at 333-335 and 338. |
| original | ac-03-lacemaking | 3 | When are the thread spools arranged in front of the patterned backdrop? | visual | 32.0-40.0 | weak | wrong | Window shows pin work and bobbins. Arranged shot about 9-14 and 131-133. |
| original | ac-03-lacemaking | 4 | When does someone cut open a round cheese in floral paper? | visual | 51.0-59.0 | possible | false confident | No cheese in the sampled frames; it is a floral lace pillow. Replaced. |
| original | ac-03-lacemaking | 5 | When does the narrator explain the price of the lace? | visual | 339.0-347.0 | weak | correctly weak | No speech about price; the on-screen card gives the time to make the piece, no price. |
| original | ac-09-origami | 1 | When does a hand first lift the golden paper off the table? | visual | 0.0-8.0 | weak | correct | Hands at 3 s, paper flipped between 5 and 6 s. |
| original | ac-09-origami | 2 | When is the paper folded into a triangle? | visual | 61.03-69.03 | weak | wrong | Triangle folds about 36-57; window shows a creased square opening and collapsing. |
| original | ac-09-origami | 3 | When is a crease pressed along the diagonal? | visual | 61.03-69.03 | weak | wrong | No diagonal crease in the window; about 36-42 and 72-78. |
| original | ac-09-origami | 4 | When is the finished model shaped into a small bird? | visual | 307.01-315.01 | weak | partly correct | Bird shape appears 311-315; head fold about 321-325, finished crane about 327-335. |
| original | ac-09-origami | 5 | When does he stir a cup of tea? | visual | 269.01-277.01 | weak | correctly weak | No tea in the sampled frames. |
| original | mx-02-motion-capture | 1 | What does the narrator say about downloading the add-on? | spoken | 73.57-76.01 | weak | wrong | Window says only 'Make sure to be in the add-on.' Answer at 30.3-44.5. |
| original | mx-02-motion-capture | 2 | Where does the narrator say the data gets sent to the armature? | mixed | 36.01-44.01 | weak | wrong | Window is download talk. Answer at 145.5-156.2. |
| original | mx-02-motion-capture | 3 | When does the node tree appear on screen? | visual | 94.01-102.01 | possible | wrong | Window shows add-on preferences only; the node editor first appears at 130 s. |
| original | mx-02-motion-capture | 4 | When does he open the mocap layout and explain the node structure? | spoken | 125.4-133.88 | possible | correct | Window opens the layout and explains the nodes. |
| original | mx-02-motion-capture | 5 | What does the narrator say about exporting to Unity? | spoken | 175.11-187.09 | weak | correctly weak | No Unity in the transcript. |
| original | mx-09-fantasy-art | 1 | Who does he thank for the ideas behind this method? | spoken | 48.99-54.01 | possible | partly correct | Window starts 'He wrote a medium.com article'; the name Paul Del Senor is spoken just before. |
| original | mx-09-fantasy-art | 2 | What does he say the prompt formula should depict? | spoken | 62.76-71.32 | weak | wrong | Answer at about 88.5-95.2. |
| original | mx-09-fantasy-art | 3 | When does a Discord chat window appear? | spoken | 101.49-103.81 | weak | wrong | Planned as a picture question, routed to speech. Discord is on screen from 0.5 to about 58 s and from about 186 s; window shows ChatGPT. |
| original | mx-09-fantasy-art | 4 | When does he paste the formula into a new chat? | spoken | 98.37-103.81 | possible | partly correct | Window has the copy step (100-103, 'let's start a new chat'); new chat at 104, pasted text at 108. |
| original | mx-09-fantasy-art | 5 | What does he say about subscription pricing? | spoken | 111.95-114.49 | weak | correctly weak | No subscription pricing in the transcript. |
| original | sp-01-jane-goodall | 1 | What is her second reason for hope? | spoken | 325.02-331.58 | strong | correct | 'Second reason is the resilience of nature' is inside. |
| original | sp-01-jane-goodall | 2 | What does she compare to cracks in a brick wall? | spoken | 219.48-222.72 | strong | partly correct | The comparison to the problems, about 224-230, is outside the window. |
| original | sp-01-jane-goodall | 3 | What happened when she began studying chimpanzees in 1960? | spoken | 20.82-31.22 | strong | correct | 'She broke all the rules' is inside. |
| original | sp-01-jane-goodall | 4 | Who formed groups at universities and schools? | spoken | 160.78-163.76 | weak | correct | 'More and more adults forming groups' is inside. |
| original | sp-01-jane-goodall | 5 | What does she say about elephants? | spoken | 267.28-271.52 | weak | correctly weak | No elephants in the transcript. |
| original | sp-07-noam-chomsky | 1 | What was the agreement between Gorbachev and the US about NATO? | spoken | 53.86-62.93 | strong | partly correct | Window has only 'There had been an agreement ... between Gorbachev. the U.S.'; the substance starts about 63. |
| original | sp-07-noam-chomsky | 2 | What did Clinton do after taking office? | spoken | 138.87-141.81 | strong | partly correct | Ends at 'What did he do?'; the answer follows. |
| original | sp-07-noam-chomsky | 3 | Why does he say there is no defence against Soviet aggression? | spoken | 41.57-44.75 | strong | partly correct | The reason, the collapse, is at 50.9, after the window. |
| original | sp-07-noam-chomsky | 4 | What does he say about the collapse of the Soviet Union? | spoken | 50.9-52.56 | possible | correct | The statement is inside this 1.7 s window. |
| original | sp-07-noam-chomsky | 5 | What does he say about the war in Iraq? | spoken | 223.82-236.38 | weak | correctly weak | The transcript mentions Iranian missiles, not the war in Iraq. |
| replacement | ac-03-lacemaking | 4 | When does she cut the threads with scissors? | visual | 311.0-319.0 | weak | correct | Scissors at the threads about 314-316. Chosen by the reviewer from frames already seen; baseline returns the same first window and badge. |
| demo step 6 (baseline) | sp-01-jane-goodall | 3 | What happened when she began studying chimpanzees in 1960? | spoken | 20.0-43.0 | strong | correct | Includes 'opened a whole new window'. |
