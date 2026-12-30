# How NutriSnap works

A guide to the code in simple words, for explaining it in an interview. Numbers link to the file they come from.
"Main run" means [`2026-12-28_licensed`](../experiments/results/2026-12-28_licensed/metrics.json), the model in the app.

## 1. In one minute

You photograph a meal. The server compares the photo with text descriptions of 189 foods and returns the five most
likely ones. You confirm the dish and choose the portion. The server multiplies the food's values per 100 g by the
weight of the portion and saves the meal.

The photo gives only the **name of the dish**. The amount always comes from you.

## 2. What happens to one photo

1. The browser makes the photo smaller (shorter side 512 px) and sends it to `/api/recognize` on the website's own address.
2. Vercel passes `/api/*` on to the API on Render ([vercel.json](../frontend/vercel.json)).
3. The API checks the login token, the request limits and the file: size, real JPEG/PNG/WebP signature, number of pixels
   ([recognize.py](../backend/app/recognize.py), [preprocess.py](../backend/app/ml/preprocess.py)).
4. The model turns the photo into 512 numbers (an *embedding*) and compares them with the foods ([pipeline.py](../backend/app/ml/pipeline.py)).
5. A 480 px copy without location data and the embedding are saved for 24 hours in MongoDB. The demo account and visitors
   without an account get no saved photo.
6. The browser shows the suggestions. When you save, [meals.py](../backend/app/meals.py) calculates the nutrition on the server.

## 3. The recognition steps

| Step | What it does | Why | Code |
|---|---|---|---|
| Preprocessing | Shorter side to 224 px, cut out the centre, normalise colours | CLIP was trained on images prepared this way | `ml/preprocess.py` |
| CLIP ViT-B/32 | Turns a photo or a sentence into 512 numbers; a matching pair gets similar numbers | It already knows many foods, so few labelled photos are needed. **OpenAI trained it, not this project** | `ml/clip_model.py` |
| Zero-shot with 7 sentences | Compares the photo with the average of 7 sentences per food | Works for all 189 foods without training. 7 sentences beat 1: 77.4% against 75.7% on the research photos (main run) | `ml/clip_model.py` |
| Linear probe | Logistic regression on CLIP's embeddings, for 68 of the 189 foods | **The part trained here**, on 734 openly licensed photos | `ml/probe.py` |
| Hybrid mix | Zero-shot decides how likely the 68 foods are together; the probe only reorders them. The others keep their zero-shot score | A probe alone could never answer with a food it wasn't trained on | `ml/pipeline.py` |
| Temperature scaling | One number (T = 1.04) corrects all confidences | Here almost no correction was needed. It never changes which food wins | `ml/calibration.py` |
| "Not sure" | Under 0.64 confidence the app asks instead of choosing | A wrong entry in a diary is worse than a question | `ml/pipeline.py` |
| "Not food" | Compares the best food sentence with 11 sentences such as "a photo of a car" | Otherwise a photo of a laptop would get a food name | `ml/clip_model.py` |
| Personalisation | Looks for similar photos that you corrected before (nearest neighbours) | It learns your dishes without training again | `ml/personalize.py` |
| Several dishes | Looks at 5 cut-outs of the photo and suggests other dishes | A thali holds more than one dish. This is a hint, not object detection | `ml/pipeline.py` |

### Making it fast enough for a free server

The model runs with ONNX Runtime on a normal processor. The image part is stored with 8-bit instead of 32-bit numbers
(*int8 quantisation*). On the build machine a photo took 19.0 ms instead of 56 ms
([report](../experiments/reports/2026-11-26_vision-hotfix.md)). On Render's much slower free server the original model took about 4.5 s per photo
([measured in September](MODEL_EVALUATION.md)); the current one has not been measured there yet.
The text part is needed only once, when the app is built; its result is saved.

### The int8 incident

On 26 November 2026 the first int8 model passed every test and then called a pizza "almonds" on the live site. Older
processors add pairs of 8-bit products in 16-bit numbers, and those can overflow. The build machine and GitHub's machines
have newer instructions (VNNI) without this problem; Render's don't. It was reproduced by emulating an older processor.

The fix was `reduce_range=True`: weights use 7 bits, so the sums fit. The app also checks itself at startup now: it embeds
a known photo and compares the result with the stored one. If they differ, recognition is switched off, because no answer
is better than a confident wrong one. The price at the time: 78.0% test accuracy, against 79.1% for the broken model
measured on a new processor.

## 4. Nutrition maths

`value = value per 100 g × grams ÷ 100` ([nutrition.py](../backend/app/services/nutrition.py)).

*Two rotis:* 80 g × 299 kcal ÷ 100 = 239 kcal. "Small" and "large" mean 25% less and more; that is a rule of thumb.

**Where the values come from:** 96 of the 189 foods copy a USDA record. For the other 93 there is no usable USDA record of the same dish, so
they are calculated from a typical recipe in [recipes.json](../backend/data/recipes.json): add up the USDA values of the raw ingredients and divide by the
cooked weight. The app marks them as approximate and shows the recipe. 78 of 260 serving weights come from USDA tables; the rest, such as 150 g for a katori, are estimates.

**Unknown values:** USDA has no sugar value for a few ingredients, such as toor dal. Then the dish shows "–". Writing 0 would be a lie.

**Even a good source can be wrong:** USDA's paneer record lists 22.5 g carbohydrate per 100 g. Milk has 4.8 g, and most of it drains off with the whey.
So the app uses queso fresco, a similar fresh cheese, and says so.

**Daily target:** the Mifflin-St Jeor formula gives the energy used at rest: `10 × kg + 6.25 × cm − 5 × age + 5` for men,
`− 161` for women, `− 78` (the middle) if you prefer not to say. It is multiplied by activity (1.2 to 1.9), then −500 kcal to lose
or +300 to gain weight.

*Example:* a man, 70 kg, 175 cm, 20 years, moderately active, keeping his weight: 1,699 × 1.55 = 2,633, rounded to 2,630 kcal.

**Safety:** no targets under 18, no weight-loss goal with a BMI under 18.5, and a lower limit for weight-loss targets.

## 5. How good is it?

All from the main run. The model chooses among all 189 foods. "Everyday" means 516 openly licensed photos from Wikimedia
Commons; "research" means 2,461 cleaner photos from two public collections that the model never trained on.

| Measure | Meaning | Everyday | Research |
|---|---|---|---|
| Top-1 | The first suggestion is right | 61.2% | 78.1% |
| Top-5 | The right food is among the five suggestions | 87.4% | 93.6% |
| Calibration error (ECE) | Average gap between confidence and reality; 0 is perfect | 0.029 | 0.070 |
| Coverage | How often the app answers without asking | 43.4% | 62.4% |
| Right when answering | How often such an answer is right | 86.2% | 93.0% |

Of 88 non-food photos, 93% were recognised as such.

**Why the training photos changed:** the first model learned from two research sets whose licence is unclear. The current one
learned only from photos with an open licence. Three options were compared ([results](../experiments/results/2026-12-28_licensing-options/metrics.json)).

**A trap I nearly fell into:** one option looked much better, because it simply preferred dishes it had photos of. When I hid
a fifth of the dishes from training, it could hardly find them any more. So the comparison now always includes hidden dishes.

The photos are split three ways: *training* photos teach the probe, *validation* photos choose the settings, *test* photos
are only for the final score.

## 6. Known weaknesses

- The portion is your choice, so calories are only as good as that choice.
- 93 foods use a typical recipe and most serving weights are estimates.
- About half of the foods have no accuracy test, and many others only a few photos.
- A dish outside the 189 is pushed onto the nearest one, or the app says "not sure".
- Similar dishes are confused, for example shawarma with burrito and dal with rasam.
- The test photos come from the web. Phone photos in a dark room may do worse.
- After corrections, the confidence is no longer calibrated.
- On a thali the app finds only a few dishes by itself; marking one dish works much better.

## Login protection

Passwords are stored only as bcrypt hashes. After login the browser holds a signed token (JWT) for 7 days. Every user has a
version number in the token; "log out everywhere" raises it and old tokens stop working.

Three limits slow down password guessing ([auth.py](../backend/app/auth.py), [ratelimit.py](../backend/app/ratelimit.py)):

1. The same address and email: 5 failures in 5 minutes, then a pause for that pair.
2. One address with any emails: 30 failures in 15 minutes.
3. One email from any address: after 5 failures a growing wait of 1, 2, 4 … up to 30 seconds.

**The trade-off:** locking an account after some failures would be stricter, but then anyone who knows your email could
lock you out. A short wait avoids that. In exchange, an attacker with many addresses can keep trying slowly, at most about
one guess every 30 seconds per account. The counters live in memory, so they are lost on restart, and a second server would need shared storage such as Redis.

## 7. Interview questions

**About the model**

1. **What did you train yourself?** One logistic regression on top of CLIP's embeddings, for 68 foods with 734 photos (about 35,000 numbers). CLIP was trained by OpenAI. For a comparison I also trained a small CNN and fine-tuned a ResNet-50, but the app doesn't use them.
2. **Why CLIP and not your own CNN?** In a comparison with 1,800 research photos my CNN reached 34.9% and CLIP with the probe 92.3% on the same 45 foods ([comparison](COMPARISON.md)).
3. **Then why does the app say 61% or 78%?** 92% is the score when only 45 foods are possible. In the app the model chooses among 189. It is right first time on 78% of the clean research photos and on 61% of everyday photos from Wikimedia Commons. I quote both.
4. **What is an embedding?** A list of 512 numbers that describes a photo. Photos with similar content get similar lists.
5. **What does zero-shot mean?** Recognising a food from its text description, without training photos.
6. **Why seven sentences per food?** The wording affects the result. An average is steadier than one sentence.
7. **Why cosine similarity?** It compares directions and ignores length, and CLIP was trained that way.
8. **Why mix the probe in only for its 68 foods?** It knows nothing else, so it would push every photo into one of them.
9. **Why logistic regression?** The embeddings already separate the foods well, it trains in seconds and at runtime it is one matrix multiplication.
10. **How did you choose the settings?** On the validation photos. The test photos were kept for the final score.

**About honesty and evaluation**

11. **How accurate are the calories, not just the dish name?** I haven't measured that. It would need weighed meals. The calories depend on the dish, on the portion you choose and on the table value, and about half of the values come from a typical recipe, not from a record of that dish.
12. **Why not estimate the portion from the photo?** One photo has no scale or depth. A guess would look exact and could be far off.
13. **What is calibration?** Among answers with 80% confidence, about 80% should be right. I measure the gap with ECE.
14. **What does temperature scaling do?** It makes all confidences higher or lower with one number. The order of the foods stays the same, so accuracy doesn't change.
15. **Is the confidence honest?** Quite: on the licensed test photos the average gap is 2.9 points. The earlier model needed a big correction (0.158 to 0.052); this one almost none.
16. **Why does the app say "not sure"?** Under the threshold it is right only 42% of the time, but the right food is in the top five 79% of the time. So showing a list makes sense.
17. **Why top-5?** The app shows five suggestions, so it measures how often one tap is enough.
18. **What is weak about your test?** About half of the foods aren't tested, many have fewer than ten photos, and none of the photos come from real users.
19. **Did the test photos leak into training?** Yes, a little: 49 test photos are exact copies of training or validation photos in the public collections. Without them the probe scores 92.1% instead of 92.3%.
20. **Did a change ever make things worse?** Yes. The model trained on licensed photos has the right dish in the top five less often on the old test set (95.7% to 93.6%), finds fewer dishes on a thali, and says "not sure" more often. I accepted that because the photo licences are clear, everyday photos improved (57.8% to 61.2%), and it is right more often when it answers.

**About running it**

21. **What happened in the int8 incident?** See above: right on my machine, wrong on Render's older processor. I reproduced it with an emulator, used 7-bit weights and added a startup check.
22. **Why did the tests miss it?** They ran on newer processors. Passing tests only speak for the machine they ran on, so I also test after deploying.
23. **Was there another quantisation problem?** Yes, the 8-bit text part. It cost about 22 points in the 188-food zero-shot test (55.1% against 77.2%, [results](../experiments/results/2026-11-26_onnx/text_precision_zero_shot.json)). It runs only once, so I use full precision there.
24. **Why ONNX Runtime and not PyTorch?** It is much smaller, and the free server has 512 MB of memory. The app peaked at about 240 MB.
25. **How does personalisation work?** It stores the embedding and the food you chose. For a new photo it finds up to five similar ones. It steps in only if the model is unsure or the photo is nearly the same.
26. **Does it learn from other users?** No. It uses only your own corrections, and you can delete them.
27. **What if the database is down?** The server keeps running, tries again and answers 503. It doesn't log you out, because your session isn't the problem.

**About the web app and security**

28. **Why does the browser never talk to Render directly?** Vercel passes the requests on, so everything has one address and CORS isn't needed.
29. **How do you know the visitor's address behind two proxies?** I trust only the entries added by the proxies I know. Vercel proves itself with a shared secret, because anyone can write an `X-Forwarded-For` header.
30. **Why bcrypt?** It is slow on purpose, so guessing stolen hashes takes long. It reads only 72 bytes, so longer passwords are refused instead of silently cut.
31. **How do you stop dangerous uploads?** The real file signature is checked, not the name. The number of pixels is checked before unpacking. The stored copy is written again, which also removes the location.
32. **Can one user see another's meals?** Every query contains the user's id from the token, and tests check it.
33. **Why MongoDB?** A meal is one document that carries its own nutrition values, so old meals stay the same when the food table changes. PostgreSQL would have worked as well.
34. **What would you do next?** Test more foods with properly licensed photos, weigh some real meals to check the recipes, and collect phone photos from users who agree.
