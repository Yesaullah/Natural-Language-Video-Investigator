# Demo rehearsal

Answer correctness is NOT checked (no labels used, footage not compared). Development videos only. Only the candidate and baseline first passes are labelled cold; later variants reuse query encodings.

## The 30 rehearsal questions (six original videos)

| variant | phase | n | errors | empty | took_ms min/med/max | rank 1 strong/possible/weak | route used | all weak | overlapping pairs | window >40s | bad frames |
|---|---|---|---|---|---|---|---|---|---|---|---|
| candidate | cold | 30 | 0 | 0 | 5/479/5552 | 6/8/16 | {'mixed': 1, 'spoken': 18, 'visual': 11} | 16 | 54 | 0 | 0 |
| baseline | cold | 30 | 0 | 0 | 4/7/19 | 3/7/20 | {'mixed': 1, 'spoken': 18, 'visual': 11} | 20 | 18 | 15 | 0 |
| candidate-compact | first | 30 | 0 | 0 | 1/2/4 | 6/8/16 | {'mixed': 1, 'spoken': 18, 'visual': 11} | 16 | 0 | 0 | 0 |
| candidate-complete | first | 30 | 0 | 0 | 1/2/5 | 5/9/16 | {'mixed': 1, 'spoken': 18, 'visual': 11} | 16 | 54 | 0 | 0 |
| candidate-both | first | 30 | 0 | 0 | 1/3.5/668 | 4/8/18 | {'mixed': 10, 'spoken': 9, 'visual': 11} | 15 | 47 | 0 | 0 |
| candidate | warm | 30 | 0 | 0 | 1/2/9 | 6/8/16 | {'mixed': 1, 'spoken': 18, 'visual': 11} | 16 | 54 | 0 | 0 |

## The 20 questions of the four added demo videos

| variant | phase | n | errors | empty | took_ms min/med/max | rank 1 strong/possible/weak | route used | all weak | overlapping pairs | window >40s | bad frames |
|---|---|---|---|---|---|---|---|---|---|---|---|
| candidate | cold | 20 | 0 | 0 | 391/493.5/675 | 2/9/9 | {'spoken': 8, 'visual': 12} | 9 | 27 | 0 | 0 |
| baseline | cold | 20 | 0 | 0 | 2/4/10 | 1/9/10 | {'spoken': 8, 'visual': 12} | 10 | 4 | 7 | 0 |
| candidate-compact | first | 20 | 0 | 0 | 1/2/8 | 2/9/9 | {'spoken': 8, 'visual': 12} | 9 | 0 | 0 | 0 |
| candidate-complete | first | 20 | 0 | 0 | 1/2/6 | 2/8/10 | {'spoken': 8, 'visual': 12} | 9 | 27 | 0 | 0 |
| candidate-both | first | 20 | 0 | 0 | 1/4/12 | 2/9/9 | {'spoken': 8, 'visual': 12} | 9 | 27 | 0 | 0 |
| candidate | warm | 20 | 0 | 0 | 1/2/7 | 2/9/9 | {'spoken': 8, 'visual': 12} | 9 | 27 | 0 | 0 |

## Variant rules

- compact: queries with results removed: 27
- complete: queries with a new rank 1: 13
- both: uncertain questions: 9
- both: uncertain questions with a new rank 1: 2
- rule violations: 0

## Failure behaviours

| check | expected | got |
|---|---|---|
| unknown video | 404 | 404 |
| unknown variant | 400 | 400 |
| empty query | 422 | 422 |
| blank query | 422 | 422 |
| 501 characters | 422 | 422 |
| 500 characters | 200 | 200 |
| media range | 206 | 206 |
| range past the end | 416 | 416 |
| media head | 200 | 200 |
| upload while off | 403 | 403 |
| upload status while off | 403 | 403 |
| unknown API path | 404 | 404 |

Distinct frame URLs checked: 321.

## Against rehearsal-2026-11-27.json

60 candidate and baseline responses compared (timings excluded); 0 differ.

## Candidate rank 1 per question

| video | question | route | window (s) | band | anomalies |
|---|---|---|---|---|---|
| ac-03-lacemaking | When does she adjust the wooden bobbins wound with silver thread? | visual>visual | 126.0-134.0 | possible |  |
| ac-03-lacemaking | When does she hold up a piece of cream-coloured lace? | visual>visual | 330.0-338.0 | possible |  |
| ac-03-lacemaking | When are the thread spools arranged in front of the patterned backdrop? | visual>visual | 32.0-40.0 | weak | all weak/low |
| ac-03-lacemaking | When does someone cut open a round cheese in floral paper? | visual>visual | 51.0-59.0 | possible |  |
| ac-03-lacemaking | When does the narrator explain the price of the lace? | spoken>visual | 339.0-347.0 | weak | all weak/low |
| ac-09-origami | When does a hand first lift the golden paper off the table? | visual>visual | 0.0-8.0 | weak | all weak/low |
| ac-09-origami | When is the paper folded into a triangle? | visual>visual | 61.0-69.0 | weak | all weak/low |
| ac-09-origami | When is a crease pressed along the diagonal? | visual>visual | 61.0-69.0 | weak | all weak/low |
| ac-09-origami | When is the finished model shaped into a small bird? | visual>visual | 307.0-315.0 | weak | all weak/low |
| ac-09-origami | When does he stir a cup of tea? | visual>visual | 269.0-277.0 | weak | all weak/low |
| mx-02-motion-capture | What does the narrator say about downloading the add-on? | spoken>spoken | 73.6-76.0 | weak | all weak/low; overlap>80% ranks 1/2; overlap>80% ranks 1/5; overlap>80% ranks 2/4 |
| mx-02-motion-capture | Where does the narrator say the data gets sent to the armature? | mixed>mixed | 36.0-44.0 | weak | all weak/low; overlap>80% ranks 2/4 |
| mx-02-motion-capture | When does the node tree appear on screen? | visual>visual | 94.0-102.0 | possible |  |
| mx-02-motion-capture | When does he open the mocap layout and explain the node structure? | spoken>spoken | 125.4-133.9 | possible | overlap>80% ranks 1/2; overlap>80% ranks 1/4; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| mx-02-motion-capture | What does the narrator say about exporting to Unity? | spoken>spoken | 175.1-187.1 | weak | all weak/low; overlap>80% ranks 1/4; overlap>80% ranks 2/4 |
| mx-09-fantasy-art | Who does he thank for the ideas behind this method? | spoken>spoken | 49.0-54.0 | possible | overlap>80% ranks 1/2; overlap>80% ranks 1/3 |
| mx-09-fantasy-art | What does he say the prompt formula should depict? | spoken>spoken | 62.8-71.3 | weak | all weak/low; overlap>80% ranks 1/3; overlap>80% ranks 2/3; overlap>80% ranks 2/5 |
| mx-09-fantasy-art | When does a Discord chat window appear? | spoken>spoken | 101.5-103.8 | weak | all weak/low; overlap>80% ranks 1/2; overlap>80% ranks 1/5; overlap>80% ranks 3/4 |
| mx-09-fantasy-art | When does he paste the formula into a new chat? | spoken>spoken | 98.4-103.8 | possible | overlap>80% ranks 1/2; overlap>80% ranks 2/3 |
| mx-09-fantasy-art | What does he say about subscription pricing? | spoken>spoken | 112.0-114.5 | weak | all weak/low; overlap>80% ranks 1/2; overlap>80% ranks 1/5; overlap>80% ranks 3/4 |
| sp-01-jane-goodall | What is her second reason for hope? | spoken>spoken | 325.0-331.6 | strong | overlap>80% ranks 1/2; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| sp-01-jane-goodall | What does she compare to cracks in a brick wall? | spoken>spoken | 219.5-222.7 | strong | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| sp-01-jane-goodall | What happened when she began studying chimpanzees in 1960? | spoken>spoken | 20.8-31.2 | strong | overlap>80% ranks 1/2; overlap>80% ranks 3/4; overlap>80% ranks 4/5 |
| sp-01-jane-goodall | Who formed groups at universities and schools? | spoken>spoken | 160.8-163.8 | weak | all weak/low; overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| sp-01-jane-goodall | What does she say about elephants? | spoken>spoken | 267.3-271.5 | weak | all weak/low; overlap>80% ranks 1/2; overlap>80% ranks 3/4; overlap>80% ranks 3/5; overlap>80% ranks 4/5 |
| sp-07-noam-chomsky | What was the agreement between Gorbachev and the US about NATO? | spoken>spoken | 53.9-62.9 | strong | overlap>80% ranks 1/2; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| sp-07-noam-chomsky | What did Clinton do after taking office? | spoken>spoken | 138.9-141.8 | strong | overlap>80% ranks 1/2; overlap>80% ranks 1/4; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| sp-07-noam-chomsky | Why does he say there is no defence against Soviet aggression? | spoken>spoken | 41.6-44.8 | strong | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| sp-07-noam-chomsky | What does he say about the collapse of the Soviet Union? | spoken>spoken | 50.9-52.6 | possible | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| sp-07-noam-chomsky | What does he say about the war in Iraq? | spoken>spoken | 223.8-236.4 | weak | all weak/low; overlap>80% ranks 1/4; overlap>80% ranks 2/3 |
| ac-01-bmx | When is a hand holding the handlebar visible? | visual>visual | 203.0-211.0 | possible |  |
| ac-01-bmx | When is tall corn shown close up? | visual>visual | 152.0-160.0 | possible |  |
| ac-01-bmx | When is a car shown on the road ahead? | visual>visual | 160.0-168.0 | weak | all weak/low |
| ac-01-bmx | When does the view show only the asphalt surface? | visual>visual | 97.0-105.0 | possible |  |
| ac-01-bmx | When are houses visible beyond the end of the road? | visual>visual | 239.0-247.0 | weak | all weak/low |
| mx-08-outreach-dashboard | When is the Art+Feminism logo shown on screen? | visual>visual | 38.0-46.0 | strong |  |
| mx-08-outreach-dashboard | When is the form to create a new program shown? | visual>visual | 115.0-123.0 | possible |  |
| mx-08-outreach-dashboard | When is a calendar for picking dates visible? | visual>visual | 185.0-193.0 | weak | all weak/low |
| mx-08-outreach-dashboard | What does the narrator say about meetup pages? | spoken>spoken | 63.9-69.5 | possible | overlap>80% ranks 1/2; overlap>80% ranks 1/4; overlap>80% ranks 3/5 |
| mx-08-outreach-dashboard | What does the narrator say about using a plus sign in the URL? | spoken>spoken | 133.2-136.6 | weak | all weak/low; overlap>80% ranks 1/2; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| sp-03-alyssa-wright | Which open source mapping tools does she say she helps to support? | spoken>spoken | 47.4-77.1 | weak | all weak/low; overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| sp-03-alyssa-wright | What does she say about female participation in these communities? | spoken>spoken | 65.9-77.1 | possible | overlap>80% ranks 1/2; overlap>80% ranks 3/5; overlap>80% ranks 4/5 |
| sp-03-alyssa-wright | What does she say about using humour? | spoken>spoken | 159.5-171.8 | weak | all weak/low; overlap>80% ranks 1/2; overlap>80% ranks 1/5; overlap>80% ranks 2/4; overlap>80% ranks 3/5 |
| sp-03-alyssa-wright | When is a caption with the speaker's name visible? | visual>visual | 53.0-61.0 | weak | all weak/low |
| sp-03-alyssa-wright | When is a question written on a card shown? | visual>visual | 61.1-69.1 | weak | all weak/low |
| sp-06-david-suzuki | What does he say about the economy? | spoken>spoken | 47.4-52.5 | weak | all weak/low; overlap>80% ranks 1/3; overlap>80% ranks 1/4; overlap>80% ranks 2/3; overlap>80% ranks 2/5 |
| sp-06-david-suzuki | Why does he say young people are not voting? | spoken>spoken | 134.1-136.4 | possible | overlap>80% ranks 1/2; overlap>80% ranks 1/3; overlap>80% ranks 4/5 |
| sp-06-david-suzuki | What does he say corporations exist for? | spoken>spoken | 104.1-108.5 | strong | overlap>80% ranks 1/2; overlap>80% ranks 2/3; overlap>80% ranks 4/5 |
| sp-06-david-suzuki | When are crowds of marchers shown? | visual>visual | 24.0-32.0 | possible |  |
| sp-06-david-suzuki | When is a statue wearing a mask visible? | visual>visual | 95.0-103.0 | possible |  |
