# Demo rehearsal 2026-11-27

Correctness of answers is NOT verified (no labels, videos not watched). Only latency, structure and anomaly flags. Dev videos only. Server started via run_demo.ps1 (free memory at start 3.5 GB, READY about 32 s after launch).

## Latency and band summary

| phase | variant | n | took_ms min/med/max | wall_ms min/med/max | rank1 bands | routes (requested>used) |
|---|---|---|---|---|---|---|
| cold | candidate | 30 | 2/382/1172 | 26/392/1187 | {'possible': 8, 'weak': 16, 'strong': 6} | {'visual>visual': 10, 'spoken>visual': 1, 'spoken>spoken': 18, 'mixed>mixed': 1} |
| cold | baseline | 30 | 3/7/16 | 6/28/44 | {'possible': 7, 'weak': 20, 'strong': 3} | {'visual>visual': 10, 'spoken>visual': 1, 'spoken>spoken': 18, 'mixed>mixed': 1} |
| warm | candidate | 30 | 1/2/6 | 14/28/34 | {'possible': 8, 'weak': 16, 'strong': 6} | {'visual>visual': 10, 'spoken>visual': 1, 'spoken>spoken': 18, 'mixed>mixed': 1} |

## Per video (candidate cold took_ms median; rank1 bands; anomaly counts candidate/baseline)

| video | cold med ms | rank1 bands | cand anomalies (excl none) | base anomalies |
|---|---|---|---|---|
| ac-03-lacemaking | 522 | {'possible': 3, 'weak': 2} | 2/5 | 4/5 |
| ac-09-origami | 463 | {'weak': 5} | 5/5 | 5/5 |
| mx-02-motion-capture | 478 | {'weak': 3, 'possible': 2} | 4/5 | 3/5 |
| mx-09-fantasy-art | 370 | {'possible': 2, 'weak': 3} | 5/5 | 5/5 |
| sp-01-jane-goodall | 364 | {'strong': 3, 'weak': 2} | 5/5 | 5/5 |
| sp-07-noam-chomsky | 376 | {'strong': 3, 'possible': 1, 'weak': 1} | 5/5 | 5/5 |

## Per query (cold candidate then cold baseline then warm candidate)

| variant/phase | video | question | route | notice | n | bands | top window (s) | dur | tr/cap/frame | frames ok | took/wall ms | anomalies |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| candidate/cold | ac-03-lacemaking | When does she adjust the wooden bobbins wound with silver thread? | visual>visual |  | 5 | p,p,p,p,p | 126.0-134.0 | 8.0 | 0/5/5 | True | 3/30 |  |
| candidate/cold | ac-03-lacemaking | When does she hold up a piece of cream-coloured lace? | visual>visual |  | 5 | p,p,p,p,p | 330.0-338.0 | 8.0 | 0/5/5 | True | 2/26 |  |
| candidate/cold | ac-03-lacemaking | When are the thread spools arranged in front of the patterned backdrop? | visual>visual |  | 5 | w,w,w,w,w | 32.0-40.0 | 8.0 | 0/5/5 | True | 522/537 | all weak/low |
| candidate/cold | ac-03-lacemaking | When does someone cut open a round cheese in floral paper? | visual>visual |  | 5 | p,w,w,w,w | 51.0-59.0 | 8.0 | 0/5/5 | True | 569/573 |  |
| candidate/cold | ac-03-lacemaking | When does the narrator explain the price of the lace? | spoken>visual | This video has no speech, so only the picture was searched. | 5 | w,w,w,w,w | 339.0-347.0 | 8.0 | 0/5/5 | True | 535/541 | all weak/low |
| candidate/cold | ac-09-origami | When does a hand first lift the golden paper off the table? | visual>visual |  | 4 | w,w,w,w | 0.0-8.0 | 8.0 | 0/4/4 | True | 480/511 | all weak/low |
| candidate/cold | ac-09-origami | When is the paper folded into a triangle? | visual>visual |  | 5 | w,w,w,w,w | 61.031633-69.031633 | 8.0 | 0/5/5 | True | 424/440 | all weak/low |
| candidate/cold | ac-09-origami | When is a crease pressed along the diagonal? | visual>visual |  | 5 | w,w,w,w,w | 61.031633-69.031633 | 8.0 | 0/5/5 | True | 437/441 | all weak/low |
| candidate/cold | ac-09-origami | When is the finished model shaped into a small bird? | visual>visual |  | 5 | w,w,w,w,w | 307.0107-315.0107 | 8.0 | 0/5/5 | True | 463/491 | all weak/low |
| candidate/cold | ac-09-origami | When does he stir a cup of tea? | visual>visual |  | 5 | w,w,w,w,w | 269.006067-277.006067 | 8.0 | 0/5/5 | True | 474/489 | all weak/low |
| candidate/cold | mx-02-motion-capture | What does the narrator say about downloading the add-on? | spoken>spoken |  | 5 | w,w,w,w,w | 73.57-76.01 | 2.4 | 5/0/5 | True | 1172/1187 | overlap>80% ranks 1/2; overlap>80% ranks 1/5; overlap>80% ranks 2/4; all weak/low |
| candidate/cold | mx-02-motion-capture | Where does the narrator say the data gets sent to the armature? | mixed>mixed |  | 5 | w,w,w,w,w | 36.007-44.007 | 8.0 | 2/3/5 | True | 1160/1179 | overlap>80% ranks 2/4; all weak/low |
| candidate/cold | mx-02-motion-capture | When does the node tree appear on screen? | visual>visual |  | 5 | p,p,p,w,w | 94.007-102.007 | 8.0 | 0/5/5 | True | 478/507 |  |
| candidate/cold | mx-02-motion-capture | When does he open the mocap layout and explain the node structure? | spoken>spoken |  | 5 | p,p,p,w,w | 125.4-133.88 | 8.5 | 5/0/5 | True | 383/401 | overlap>80% ranks 1/2; overlap>80% ranks 1/4; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| candidate/cold | mx-02-motion-capture | What does the narrator say about exporting to Unity? | spoken>spoken |  | 5 | w,w,w,w,w | 175.11-187.09 | 12.0 | 5/0/5 | True | 382/386 | overlap>80% ranks 1/4; overlap>80% ranks 2/4; all weak/low |
| candidate/cold | mx-09-fantasy-art | Who does he thank for the ideas behind this method? | spoken>spoken |  | 5 | p,p,w,w,w | 48.99-54.01 | 5.0 | 5/0/5 | True | 370/385 | overlap>80% ranks 1/2; overlap>80% ranks 1/3 |
| candidate/cold | mx-09-fantasy-art | What does he say the prompt formula should depict? | spoken>spoken |  | 5 | w,w,w,w,w | 62.76-71.32 | 8.6 | 5/0/5 | True | 372/376 | overlap>80% ranks 1/3; overlap>80% ranks 2/3; overlap>80% ranks 2/5; all weak/low |
| candidate/cold | mx-09-fantasy-art | When does a Discord chat window appear? | spoken>spoken |  | 5 | w,w,w,w,w | 101.49-103.81 | 2.3 | 5/0/5 | True | 367/386 | overlap>80% ranks 1/2; overlap>80% ranks 1/5; overlap>80% ranks 3/4; all weak/low |
| candidate/cold | mx-09-fantasy-art | When does he paste the formula into a new chat? | spoken>spoken |  | 5 | p,p,w,w,w | 98.37-103.81 | 5.4 | 5/0/5 | True | 378/393 | overlap>80% ranks 1/2; overlap>80% ranks 2/3 |
| candidate/cold | mx-09-fantasy-art | What does he say about subscription pricing? | spoken>spoken |  | 5 | w,w,w,w,w | 111.95-114.49 | 2.5 | 5/0/5 | True | 365/369 | overlap>80% ranks 1/2; overlap>80% ranks 1/5; overlap>80% ranks 3/4; all weak/low |
| candidate/cold | sp-01-jane-goodall | What is her second reason for hope? | spoken>spoken |  | 5 | s,s,s,p,w | 325.02-331.58 | 6.6 | 5/0/5 | True | 364/377 | overlap>80% ranks 1/2; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| candidate/cold | sp-01-jane-goodall | What does she compare to cracks in a brick wall? | spoken>spoken |  | 5 | s,p,p,w,w | 219.48-222.72 | 3.2 | 5/0/5 | True | 373/379 | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| candidate/cold | sp-01-jane-goodall | What happened when she began studying chimpanzees in 1960? | spoken>spoken |  | 5 | s,s,w,w,w | 20.82-31.22 | 10.4 | 5/0/5 | True | 384/390 | overlap>80% ranks 1/2; overlap>80% ranks 3/4; overlap>80% ranks 4/5 |
| candidate/cold | sp-01-jane-goodall | Who formed groups at universities and schools? | spoken>spoken |  | 5 | w,w,w,w,w | 160.78-163.76 | 3.0 | 5/0/5 | True | 343/349 | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5; all weak/low |
| candidate/cold | sp-01-jane-goodall | What does she say about elephants? | spoken>spoken |  | 5 | w,w,w,w,w | 267.28-271.52 | 4.2 | 5/0/5 | True | 360/375 | overlap>80% ranks 1/2; overlap>80% ranks 3/4; overlap>80% ranks 3/5; overlap>80% ranks 4/5; all weak/low |
| candidate/cold | sp-07-noam-chomsky | What was the agreement between Gorbachev and the US about NATO? | spoken>spoken |  | 5 | s,s,p,p,p | 53.86-62.93 | 9.1 | 5/0/5 | True | 385/401 | overlap>80% ranks 1/2; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| candidate/cold | sp-07-noam-chomsky | What did Clinton do after taking office? | spoken>spoken |  | 5 | s,s,s,s,w | 138.87-141.81 | 2.9 | 5/0/5 | True | 362/378 | overlap>80% ranks 1/2; overlap>80% ranks 1/4; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| candidate/cold | sp-07-noam-chomsky | Why does he say there is no defence against Soviet aggression? | spoken>spoken |  | 5 | s,s,s,p,p | 41.57-44.75 | 3.2 | 5/0/5 | True | 366/382 | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| candidate/cold | sp-07-noam-chomsky | What does he say about the collapse of the Soviet Union? | spoken>spoken |  | 5 | p,p,w,w,w | 50.9-52.56 | 1.7 | 5/0/5 | True | 376/381 | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| candidate/cold | sp-07-noam-chomsky | What does he say about the war in Iraq? | spoken>spoken |  | 5 | w,w,w,w,w | 223.82-236.38 | 12.6 | 5/0/5 | True | 428/443 | overlap>80% ranks 1/4; overlap>80% ranks 2/3; all weak/low |
| baseline/cold | ac-03-lacemaking | When does she adjust the wooden bobbins wound with silver thread? | visual>visual |  | 5 | p,p,p,p,p | 126.0-134.0 | 8.0 | 0/0/5 | True | 7/12 | overlap>80% ranks 1/4 |
| baseline/cold | ac-03-lacemaking | When does she hold up a piece of cream-coloured lace? | visual>visual |  | 5 | p,p,p,p,p | 330.0-338.0 | 8.0 | 0/0/5 | True | 5/22 |  |
| baseline/cold | ac-03-lacemaking | When are the thread spools arranged in front of the patterned backdrop? | visual>visual |  | 5 | w,w,w,w,w | 32.0-40.0 | 8.0 | 0/0/5 | True | 7/33 | all weak/low |
| baseline/cold | ac-03-lacemaking | When does someone cut open a round cheese in floral paper? | visual>visual |  | 5 | p,w,w,w,w | 51.0-59.0 | 8.0 | 0/0/5 | True | 5/30 | overlap>80% ranks 1/4 |
| baseline/cold | ac-03-lacemaking | When does the narrator explain the price of the lace? | spoken>visual | This video has no speech, so only the picture was searched. | 5 | w,w,w,w,w | 339.0-347.0 | 8.0 | 0/0/5 | True | 7/33 | overlap>80% ranks 3/5; all weak/low |
| baseline/cold | ac-09-origami | When does a hand first lift the golden paper off the table? | visual>visual |  | 5 | w,w,w,w,w | 0.0-8.0 | 8.0 | 0/0/5 | True | 4/27 | overlap>80% ranks 1/2; all weak/low |
| baseline/cold | ac-09-origami | When is the paper folded into a triangle? | visual>visual |  | 5 | w,w,w,w,w | 61.031633-69.031633 | 8.0 | 0/0/5 | True | 4/8 | all weak/low |
| baseline/cold | ac-09-origami | When is a crease pressed along the diagonal? | visual>visual |  | 5 | w,w,w,w,w | 61.031633-69.031633 | 8.0 | 0/0/5 | True | 4/23 | all weak/low |
| baseline/cold | ac-09-origami | When is the finished model shaped into a small bird? | visual>visual |  | 5 | w,w,w,w,w | 307.0107-315.0107 | 8.0 | 0/0/5 | True | 3/6 | overlap>80% ranks 1/2; all weak/low |
| baseline/cold | ac-09-origami | When does he stir a cup of tea? | visual>visual |  | 5 | w,w,w,w,w | 269.006067-277.006067 | 8.0 | 0/0/5 | True | 3/6 | all weak/low |
| baseline/cold | mx-02-motion-capture | What does the narrator say about downloading the add-on? | spoken>spoken |  | 5 | w,w,w,w,w | 73.0-97.0 | 24.0 | 5/0/5 | True | 5/8 | all weak/low |
| baseline/cold | mx-02-motion-capture | Where does the narrator say the data gets sent to the armature? | mixed>mixed |  | 5 | w,w,w,w,w | 36.007-44.007 | 8.0 | 0/0/5 | True | 8/29 | all weak/low |
| baseline/cold | mx-02-motion-capture | When does the node tree appear on screen? | visual>visual |  | 5 | p,p,p,w,w | 94.007-102.007 | 8.0 | 0/0/5 | True | 16/40 |  |
| baseline/cold | mx-02-motion-capture | When does he open the mocap layout and explain the node structure? | spoken>spoken |  | 5 | p,w,w,w,w | 125.0-134.0 | 9.0 | 5/0/5 | True | 9/38 |  |
| baseline/cold | mx-02-motion-capture | What does the narrator say about exporting to Unity? | spoken>spoken |  | 5 | w,w,w,w,w | 0.0-3.0 | 3.0 | 5/0/5 | True | 7/37 | all weak/low |
| baseline/cold | mx-09-fantasy-art | Who does he thank for the ideas behind this method? | spoken>spoken |  | 3 | w,w,w | 39.0-59.0 | 20.0 | 3/0/3 | True | 16/44 | window >40s; overlap>80% ranks 1/3; all weak/low |
| baseline/cold | mx-09-fantasy-art | What does he say the prompt formula should depict? | spoken>spoken |  | 4 | w,w,w,w | 111.0-152.0 | 41.0 | 4/0/4 | True | 10/36 | window >40s; overlap>80% ranks 1/3; overlap>80% ranks 2/3; all weak/low |
| baseline/cold | mx-09-fantasy-art | When does a Discord chat window appear? | spoken>spoken |  | 3 | w,w,w | 304.0-351.929 | 47.9 | 3/0/3 | True | 8/21 | window >40s; overlap>80% ranks 2/3; all weak/low |
| baseline/cold | mx-09-fantasy-art | When does he paste the formula into a new chat? | spoken>spoken |  | 4 | w,w,w,w | 58.0-112.0 | 54.0 | 4/0/4 | True | 13/43 | window >40s; overlap>80% ranks 1/4; overlap>80% ranks 2/4; all weak/low |
| baseline/cold | mx-09-fantasy-art | What does he say about subscription pricing? | spoken>spoken |  | 4 | w,w,w,w | 111.0-137.0 | 26.0 | 4/0/4 | True | 10/39 | window >40s; overlap>80% ranks 1/2; all weak/low |
| baseline/cold | sp-01-jane-goodall | What is her second reason for hope? | spoken>spoken |  | 4 | w,w,w,w | 231.0-277.0 | 46.0 | 4/0/4 | True | 9/37 | window >40s; all weak/low |
| baseline/cold | sp-01-jane-goodall | What does she compare to cracks in a brick wall? | spoken>spoken |  | 4 | p,w,w,w | 219.0-231.0 | 12.0 | 4/0/4 | True | 8/35 | window >40s; overlap>80% ranks 1/4; overlap>80% ranks 2/3 |
| baseline/cold | sp-01-jane-goodall | What happened when she began studying chimpanzees in 1960? | spoken>spoken |  | 5 | s,w,w,w,w | 20.0-43.0 | 23.0 | 5/0/5 | True | 6/22 | window >40s |
| baseline/cold | sp-01-jane-goodall | Who formed groups at universities and schools? | spoken>spoken |  | 4 | w,w,w,w | 160.0-164.0 | 4.0 | 4/0/4 | True | 8/22 | window >40s; overlap>80% ranks 3/4; all weak/low |
| baseline/cold | sp-01-jane-goodall | What does she say about elephants? | spoken>spoken |  | 5 | w,w,w,w,w | 20.0-43.0 | 23.0 | 5/0/5 | True | 8/32 | window >40s; overlap>80% ranks 1/4; all weak/low |
| baseline/cold | sp-07-noam-chomsky | What was the agreement between Gorbachev and the US about NATO? | spoken>spoken |  | 5 | p,p,w,w,w | 53.0-60.0 | 7.0 | 5/0/5 | True | 5/29 | window >40s |
| baseline/cold | sp-07-noam-chomsky | What did Clinton do after taking office? | spoken>spoken |  | 5 | s,w,w,w,w | 118.0-148.0 | 30.0 | 5/0/5 | True | 6/20 | window >40s; overlap>80% ranks 1/3; overlap>80% ranks 2/3 |
| baseline/cold | sp-07-noam-chomsky | Why does he say there is no defence against Soviet aggression? | spoken>spoken |  | 5 | s,p,w,w,w | 38.0-48.0 | 10.0 | 5/0/5 | True | 4/8 | window >40s |
| baseline/cold | sp-07-noam-chomsky | What does he say about the collapse of the Soviet Union? | spoken>spoken |  | 5 | w,w,w,w,w | 50.0-53.0 | 3.0 | 5/0/5 | True | 4/26 | window >40s; all weak/low |
| baseline/cold | sp-07-noam-chomsky | What does he say about the war in Iraq? | spoken>spoken |  | 5 | w,w,w,w,w | 16.0-28.0 | 12.0 | 5/0/5 | True | 6/21 | window >40s; all weak/low |
| candidate/warm | ac-03-lacemaking | When does she adjust the wooden bobbins wound with silver thread? | visual>visual |  | 5 | p,p,p,p,p | 126.0-134.0 | 8.0 | 0/5/5 | True | 5/34 |  |
| candidate/warm | ac-03-lacemaking | When does she hold up a piece of cream-coloured lace? | visual>visual |  | 5 | p,p,p,p,p | 330.0-338.0 | 8.0 | 0/5/5 | True | 5/31 |  |
| candidate/warm | ac-03-lacemaking | When are the thread spools arranged in front of the patterned backdrop? | visual>visual |  | 5 | w,w,w,w,w | 32.0-40.0 | 8.0 | 0/5/5 | True | 6/32 | all weak/low |
| candidate/warm | ac-03-lacemaking | When does someone cut open a round cheese in floral paper? | visual>visual |  | 5 | p,w,w,w,w | 51.0-59.0 | 8.0 | 0/5/5 | True | 4/31 |  |
| candidate/warm | ac-03-lacemaking | When does the narrator explain the price of the lace? | spoken>visual | This video has no speech, so only the picture was searched. | 5 | w,w,w,w,w | 339.0-347.0 | 8.0 | 0/5/5 | True | 2/29 | all weak/low |
| candidate/warm | ac-09-origami | When does a hand first lift the golden paper off the table? | visual>visual |  | 4 | w,w,w,w | 0.0-8.0 | 8.0 | 0/4/4 | True | 2/29 | all weak/low |
| candidate/warm | ac-09-origami | When is the paper folded into a triangle? | visual>visual |  | 5 | w,w,w,w,w | 61.031633-69.031633 | 8.0 | 0/5/5 | True | 4/33 | all weak/low |
| candidate/warm | ac-09-origami | When is a crease pressed along the diagonal? | visual>visual |  | 5 | w,w,w,w,w | 61.031633-69.031633 | 8.0 | 0/5/5 | True | 4/33 | all weak/low |
| candidate/warm | ac-09-origami | When is the finished model shaped into a small bird? | visual>visual |  | 5 | w,w,w,w,w | 307.0107-315.0107 | 8.0 | 0/5/5 | True | 4/29 | all weak/low |
| candidate/warm | ac-09-origami | When does he stir a cup of tea? | visual>visual |  | 5 | w,w,w,w,w | 269.006067-277.006067 | 8.0 | 0/5/5 | True | 2/29 | all weak/low |
| candidate/warm | mx-02-motion-capture | What does the narrator say about downloading the add-on? | spoken>spoken |  | 5 | w,w,w,w,w | 73.57-76.01 | 2.4 | 5/0/5 | True | 1/30 | overlap>80% ranks 1/2; overlap>80% ranks 1/5; overlap>80% ranks 2/4; all weak/low |
| candidate/warm | mx-02-motion-capture | Where does the narrator say the data gets sent to the armature? | mixed>mixed |  | 5 | w,w,w,w,w | 36.007-44.007 | 8.0 | 2/3/5 | True | 3/19 | overlap>80% ranks 2/4; all weak/low |
| candidate/warm | mx-02-motion-capture | When does the node tree appear on screen? | visual>visual |  | 5 | p,p,p,w,w | 94.007-102.007 | 8.0 | 0/5/5 | True | 4/32 |  |
| candidate/warm | mx-02-motion-capture | When does he open the mocap layout and explain the node structure? | spoken>spoken |  | 5 | p,p,p,w,w | 125.4-133.88 | 8.5 | 5/0/5 | True | 1/28 | overlap>80% ranks 1/2; overlap>80% ranks 1/4; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| candidate/warm | mx-02-motion-capture | What does the narrator say about exporting to Unity? | spoken>spoken |  | 5 | w,w,w,w,w | 175.11-187.09 | 12.0 | 5/0/5 | True | 2/17 | overlap>80% ranks 1/4; overlap>80% ranks 2/4; all weak/low |
| candidate/warm | mx-09-fantasy-art | Who does he thank for the ideas behind this method? | spoken>spoken |  | 5 | p,p,w,w,w | 48.99-54.01 | 5.0 | 5/0/5 | True | 2/31 | overlap>80% ranks 1/2; overlap>80% ranks 1/3 |
| candidate/warm | mx-09-fantasy-art | What does he say the prompt formula should depict? | spoken>spoken |  | 5 | w,w,w,w,w | 62.76-71.32 | 8.6 | 5/0/5 | True | 2/15 | overlap>80% ranks 1/3; overlap>80% ranks 2/3; overlap>80% ranks 2/5; all weak/low |
| candidate/warm | mx-09-fantasy-art | When does a Discord chat window appear? | spoken>spoken |  | 5 | w,w,w,w,w | 101.49-103.81 | 2.3 | 5/0/5 | True | 2/16 | overlap>80% ranks 1/2; overlap>80% ranks 1/5; overlap>80% ranks 3/4; all weak/low |
| candidate/warm | mx-09-fantasy-art | When does he paste the formula into a new chat? | spoken>spoken |  | 5 | p,p,w,w,w | 98.37-103.81 | 5.4 | 5/0/5 | True | 2/15 | overlap>80% ranks 1/2; overlap>80% ranks 2/3 |
| candidate/warm | mx-09-fantasy-art | What does he say about subscription pricing? | spoken>spoken |  | 5 | w,w,w,w,w | 111.95-114.49 | 2.5 | 5/0/5 | True | 2/15 | overlap>80% ranks 1/2; overlap>80% ranks 1/5; overlap>80% ranks 3/4; all weak/low |
| candidate/warm | sp-01-jane-goodall | What is her second reason for hope? | spoken>spoken |  | 5 | s,s,s,p,w | 325.02-331.58 | 6.6 | 5/0/5 | True | 1/14 | overlap>80% ranks 1/2; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| candidate/warm | sp-01-jane-goodall | What does she compare to cracks in a brick wall? | spoken>spoken |  | 5 | s,p,p,w,w | 219.48-222.72 | 3.2 | 5/0/5 | True | 1/16 | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| candidate/warm | sp-01-jane-goodall | What happened when she began studying chimpanzees in 1960? | spoken>spoken |  | 5 | s,s,w,w,w | 20.82-31.22 | 10.4 | 5/0/5 | True | 1/16 | overlap>80% ranks 1/2; overlap>80% ranks 3/4; overlap>80% ranks 4/5 |
| candidate/warm | sp-01-jane-goodall | Who formed groups at universities and schools? | spoken>spoken |  | 5 | w,w,w,w,w | 160.78-163.76 | 3.0 | 5/0/5 | True | 1/16 | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5; all weak/low |
| candidate/warm | sp-01-jane-goodall | What does she say about elephants? | spoken>spoken |  | 5 | w,w,w,w,w | 267.28-271.52 | 4.2 | 5/0/5 | True | 1/15 | overlap>80% ranks 1/2; overlap>80% ranks 3/4; overlap>80% ranks 3/5; overlap>80% ranks 4/5; all weak/low |
| candidate/warm | sp-07-noam-chomsky | What was the agreement between Gorbachev and the US about NATO? | spoken>spoken |  | 5 | s,s,p,p,p | 53.86-62.93 | 9.1 | 5/0/5 | True | 2/16 | overlap>80% ranks 1/2; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| candidate/warm | sp-07-noam-chomsky | What did Clinton do after taking office? | spoken>spoken |  | 5 | s,s,s,s,w | 138.87-141.81 | 2.9 | 5/0/5 | True | 2/17 | overlap>80% ranks 1/2; overlap>80% ranks 1/4; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| candidate/warm | sp-07-noam-chomsky | Why does he say there is no defence against Soviet aggression? | spoken>spoken |  | 5 | s,s,s,p,p | 41.57-44.75 | 3.2 | 5/0/5 | True | 2/30 | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| candidate/warm | sp-07-noam-chomsky | What does he say about the collapse of the Soviet Union? | spoken>spoken |  | 5 | p,p,w,w,w | 50.9-52.56 | 1.7 | 5/0/5 | True | 2/17 | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| candidate/warm | sp-07-noam-chomsky | What does he say about the war in Iraq? | spoken>spoken |  | 5 | w,w,w,w,w | 223.82-236.38 | 12.6 | 5/0/5 | True | 2/31 | overlap>80% ranks 1/4; overlap>80% ranks 2/3; all weak/low |

Band letters: s=strong, p=possible, w=weak.