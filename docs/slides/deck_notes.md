# AnnaDrishti: speaker notes (slides 6 and 8 together take about 90 seconds)

Numbers are read from the project files by `make_deck.py` (data as of 2026-12-02).

## Slide 1: Team Details

Team Sangam, led by Arulsrinivaasan. Members: Arulsrinivaasan, Nymisha Herrera Nimmagadda, Saket Kumar. The problem: a small farmer must decide what to sow, and when, before knowing how the season will turn out. Most farm rain-fed land of about one hectare, fewer than half get any expert advice, and the facts that could help sit in separate public datasets they never see. AnnaDrishti joins those datasets for each of the 753 districts and answers before every sowing season.

## Slide 2: One decision, made without advice

Start with the farmer. Before sowing they must choose crop, variety and date without knowing the season. Most farms are small and rain-fed, fewer than half of farm households get any expert advice, timing matters, and advice works better heard than read. Each row pairs one of those facts with what the prototype gives the farmer today. The evidence figures on this slide are from outside sources, not from our data. 86% of holdings are under 2 ha: 126.06 million of 146.45 million operational holdings are marginal or small; the average holding is 1.08 ha (Agriculture Census 2015-16 (PIB, Ministry of Agriculture, 17 Dec 2024), https://pib.gov.in/PressReleasePage.aspx?PRID=2085181). over half of sown land is rainfed: 51% of net sown area; a May 2026 PIB backgrounder says 'nearly 60 percent' (ICAR-CRIDA authors, Indian Farming, Jan 2025, https://epubs.icar.org.in/index.php/IndFarm/article/download/163877/59160/452052). Fewer than half of farm households got any advice: 48.7% (Jul-Dec 2018) and 42.2% (Jan-Jun 2019) of agricultural households accessed technical advice (NSS 77th round, Report 587, https://ruralindiaonline.org/en/library/resource/situation-assessment-of-agricultural-households-and-land-and-livestock-holdings-of-households-in-rural-india/). Farmers changed sown area by a fifth when given an early forecast: Telangana, 250 villages: farmers told 4-6 weeks ahead that the monsoon would be later than they expected cut cultivated land by 22% (working paper) (Burlig, Jina, Kelley, Lane and Sahai, NBER Working Paper 32173, 2024, https://www.nber.org/digest/202406/weather-forecasts-and-farming-practices-india). 90% of invited households used a voice line: Avaaj Otalo phone line, Gujarat, 1,200 households: 90% called in, 22 calls each on average; no overall yield gain was found; a phone line, not a web app (Cole and Fernando, J-PAL evaluation summary, https://www.povertyactionlab.org/evaluation/mobile-phone-based-agricultural-extension-india). Honest limits: the voice study was a phone line, ours is a web app; we have not yet tested with real farmers.

## Slide 3: Brief about the idea

One sentence: before each sowing season, every one of the 753 districts gets a plain answer: how much attention does its food system need, why, and what should be prepared. For Rabi 2026-27, which is sowing now, 206 districts are in the Act now band, and 43.2 crore people live in them (assuming El Niño holds). Three people use it, all from the same district record: the farmer, who can talk to it in 9 languages, the district officer (7 departments), and the state planner.

## Slide 4: Opportunities

How is it different: most tools show weather or crop numbers. We turn them into a ranked action list for every district, show how confident we are, give a reason for each action, and publish what failed in our tests. How it solves the problem: it warns before sowing, when action is still possible, and says what to prepare and how much for 7 departments; farmers get advice by voice in their language. USP: depth of data joined across sectors. 14 public datasets from 3 sectors (Weather & climate, Farms & food, People) are joined into one record for each of 753 districts. A harvest model tested on about 13,267 district-years, ECMWF's AI weather model for 7-day rain, and Gemini all read that record, so a farmer's answer can combine the season outlook, recent rain, groundwater, past harvests and prices instead of one fact at a time. Built today: the join, the models, the advice and the voice call. Planned: a phone line, agronomist review of the knowledge base, a field pilot.

## Slide 5: List of features offered by the solution

Six things the prototype does. The India map for planners. A confidence level and a reason for every action. Briefs for officers. Farmer advice where the farmer picks every crop they grow. A voice advisor in the farmer's language. And what-if scenarios with a 7-day rain outlook from the ECMWF open data models, credited to Open-Meteo.

## Slide 6: Process flow diagram or Use-case diagram

Meet a farmer in Kalaburagi who grows wheat and gram and worries there will be too little rain. Before sowing, they open AnnaDrishti on a phone, pick their district and language, and tap call. The advisor first asks what they grow and whether it is sown yet. Then it looks up that district: the season outlook, recent rain and the week ahead, groundwater, and how these crops fared in past El Niño years. It answers in their language, one step at a time, with the reason, such as choosing an early-maturing gram variety and keeping moisture in the soil. The farmer decides before the seed goes in.

## Slide 7: Wireframes/Mock diagrams of the proposed solution (optional)

These are real screenshots of the running prototype, one per role, not mock-ups. The planner sees the map and a ranked list. The district officer sees the band, how confident we are and why, then actions. The farmer, on a phone, tells us the land, water and every crop they grow (up to five).

## Slide 8: Architecture diagram of the proposed solution

Behind that call are four blocks. First, fourteen public datasets from three sectors: weather and climate, farms and food, and people. Second, we join them into one record for each of 753 districts. That join is our core. Third, models read the record: a harvest model tested on thirteen thousand district-years, and ECMWF's AI weather model for the week's rain. Fourth, Gemini on Vertex AI turns the record into advice and speaks it, and it must look every number up, never guess. Everything is served from Cloud Run. The same record gives officers their action list, so farmer and officer hear one story.

## Slide 9: Technologies to be used in the solution

Google Cloud carries the product: Cloud Run for the app, Vertex AI for Gemini 3.8 Flash and Gemini Live voice, BigQuery with AI.FORECAST for the TimesFM second opinion, Earth Engine for satellite layers, Cloud Storage. The models are a LightGBM harvest model and the risk score; the 7-day rain outlook is ECMWF open data through Open-Meteo, credited on screen. The app is FastAPI and React.

## Slide 10: Estimated implementation cost (optional)

This slide is optional. We list what the running cost depends on: Cloud Run hosting, Vertex AI calls for Gemini text and voice, BigQuery, Earth Engine. The data itself is public. We have no measured cost figures in the project files, so the estimate is left as 'to be added' for the owner to fill in.

## Slide 11: Snapshots of the prototype

A tour of the real running app, six screens: the India map of 753 districts; a district page with its confidence line; the action list where each action has a quantity and a Why; the farmer's form with several crops picked; the voice advisor; and the How it works page. The two screenshots on the right are the 'Why this district' reasons and the Confidence line expanded. The live call screen itself is not shown because it needs a microphone.

## Slide 12: Prototype Performance report/Benchmarking

We tested the prototype the hard way: train on earlier years, predict later ones, and compare with simple guesses. Our harvest-loss estimate ranks districts better than rain alone or a district's own average, and is about level with 'same as last year', which we say plainly. The picture also lists what testing made us fix, the risk-score check against districts that really had bad harvests, and the checks on Gemini. Limits are on the slide: season rain cannot be forecast per district, TimesFM is display only, and language checks still need native speakers. The full numbers are in docs/BENCHMARKS.md and artifacts/benchmarks.

## Slide 13: Additional Details/Future Development (if any)

We say the limits out loud. District rainfall for a whole season cannot be predicted, so we show scenarios. Our harvest model is about as good as 'same as last year', not clearly better. TimesFM did worse than a long-run average, so it is display only. The farm-advice knowledge base (244 entries) was drafted by machine from ICAR, agricultural university and government sources and still needs agronomist review. Next: agronomist and native-speaker review, a test with forecasts made before sowing, and a pilot with real users.

## Slide 14: Provide links to your:

Public repository: github.com/mesaketk/annadrishti. Live product on Cloud Run: the annadrishti run.app address. The 3-minute demo video link is still to be added by the owner.

## Slide 15: How confident, and why

Every district now carries a confidence level. For Rabi 2026-27: 304 high, 148 medium, 283 low, of 735 scored. The level comes from three checks: does the band stay the same when we re-weight the score 500 times, do the model and past El Niño years agree, and were any key inputs estimated. It measures how sensitive the band is to our weighting, not forecast uncertainty. Every action also carries a 'Why' line built from the district's own data.

## Slide 16: How a voice call goes

How a voice call goes, from recorded test calls of the redesigned agent. It opens with the season message and asks about the farm, one question at a time. When the farmer asks what to do, it looks up the district's data and a knowledge base, then explains the step and the reason. In 18 automatic test calls it asked about the farm before advising in 100% of calls, every spoken number traced to data in 100% of turns, and 3 of 3 distress calls were offered helplines with 0 of 15 by mistake. Answers grew from a median of 30 to 38.5 words. These were text-in tests with spoken answers; no human raters yet.

## Slide 17: Thank you

Thank you. Team Sangam: Arulsrinivaasan, Nymisha Herrera Nimmagadda, Saket Kumar. Live product and code links are on the links slide.
