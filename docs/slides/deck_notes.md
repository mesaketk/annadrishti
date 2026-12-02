# AnnaDrishti: speaker notes (about 3 minutes if you use slides 3, 6, 8, 11, 12 and 15)

Numbers are read from the project files by `make_deck.py` (data as of 2026-12-02).

## Slide 1: Team Details

Team Sangam: Arulsrinivaasan, Nymisha Herrera Nimmagadda, Saket Kumar. Team leader name still to be confirmed by the owner. The problem: a weather shock such as El Niño reaches India's food system before officials and farmers know what to prepare. AnnaDrishti answers that for each of the 753 districts, before every sowing season.

## Slide 2: Brief about the idea

One sentence: before each sowing season, every one of the 753 districts gets a plain answer: how much attention does its food system need, why, and what should be prepared. For Rabi 2026-27, which is sowing now, 206 districts are in the Act now band, and 43.2 crore people live in them (assuming El Niño holds). Three people use it: the state planner, the district officer (7 departments), and the farmer, who can also talk to it in 9 languages.

## Slide 3: Opportunities

How is it different: most tools show weather or crop numbers. We turn them into a ranked action list for every district, show how confident we are, give a reason for each action, and publish what failed in our tests. How it solves the problem: it warns before sowing, when action is still possible, and says what to prepare and how much for 7 departments; farmers get advice by voice in their language. USP: a voice advisor that asks about the farm, checks district data before it answers, explains why, speaks gently, and offers helplines.

## Slide 4: List of features offered by the solution

Six things the prototype does. The India map for planners. A confidence level and a reason for every action. Briefs for officers. Farmer advice where the farmer picks every crop they grow. A voice advisor in the farmer's language. And what-if scenarios with a 7-day rain outlook from the ECMWF open data models, credited to Open-Meteo.

## Slide 5: Process flow diagram or Use-case diagram

Frame 1 is the whole picture: three actors inside one system, five use cases each, and the same back-end behind them. Frame 2, the back-end that all three trigger: data refresh feeds the models, the models feed a risk band with a confidence level, the band drives actions with reasons, and Gemini turns those results into briefs, advice and speech. Frame 3, the state planner: reads the India map and ranked list for a season and weather scenario, exports what to prepare with how each total is worked out, downloads the district action table as CSV, replays past years, and can ask questions in chat. Frame 4, the district officer: opens a district, sees the band with its confidence and reasons, gets a brief for one of 7 departments written by Gemini from the district's own numbers, reads each action with quantity, date and why, and asks follow-ups in chat. Frame 5, the farmer: picks district and language, selects several crops, gets written advice they can listen to, or starts a voice call where the agent asks about the farm, looks up district data and the knowledge base, and explains what to do and why. If the farmer sounds distressed it offers helplines, and when it cannot help it hands off to the Kisan Call Centre. The picture animates in slideshow mode.

## Slide 6: Wireframes/Mock diagrams of the proposed solution (optional)

These are real screenshots of the running prototype, one per role, not mock-ups. The planner sees the map and a ranked list. The district officer sees the band, how confident we are and why, then actions. The farmer, on a phone, tells us the land, water and every crop they grow (up to five).

## Slide 7: Architecture diagram of the proposed solution

Frame 1 shows the two flows. Green is the batch data flow, bottom to top: public sources (IMD, NOAA, crop statistics, NFHS and Poshan, Census, groundwater, prices, PDS, NREGA, satellite layers from Earth Engine, and the ECMWF rain outlook through Open-Meteo) go into a Python pipeline that runs daily, monthly or each season. It maps everything to 753 districts, fills gaps, runs the harvest model (LightGBM, with crop water and heat features for rabi), the risk score and bands, the confidence check with 500 re-weightings, the action reasons and the 7-day outlook, then exports JSON artifacts. Those are loaded into BigQuery (TimesFM is a display-only second opinion) and stored as JSON that the app reads at start-up. Indigo is the live request flow, top to bottom: the React web app calls the FastAPI app on Cloud Run in asia-south1 over REST or a WebSocket. The app has rate limits, daily caps and a grounding check, so every number spoken or written must come from the data. Frame 3, an officer brief: the app reads the district's numbers and Gemini 3.8 Flash on Vertex AI writes the brief. Frame 4, a voice call: audio goes over the WebSocket to Gemini Live, which calls data tools and searches the cited knowledge base, then explains why; audio and tool calls travel both ways. Frame 5, delivery: GitHub, Cloud Build, Artifact Registry, then a new Cloud Run revision.

## Slide 8: Technologies to be used in the solution

Google Cloud carries the product: Cloud Run for the app, Vertex AI for Gemini 3.8 Flash and Gemini Live voice, BigQuery with AI.FORECAST for the TimesFM second opinion, Earth Engine for satellite layers, Cloud Storage. The models are a LightGBM harvest model and the risk score; the 7-day rain outlook is ECMWF open data through Open-Meteo, credited on screen. The app is FastAPI and React.

## Slide 9: Estimated implementation cost (optional)

This slide is optional. We list what the running cost depends on: Cloud Run hosting, Vertex AI calls for Gemini text and voice, BigQuery, Earth Engine. The data itself is public. We have no measured cost figures in the project files, so the estimate is left as 'to be added' for the owner to fill in.

## Slide 10: Snapshots of the prototype

A tour of the real running app, six screens: the India map of 753 districts; a district page with its confidence line; the action list where each action has a quantity and a Why; the farmer's form with several crops picked; the voice advisor; and the How it works page. The two screenshots on the right are the 'Why this district' reasons and the Confidence line expanded. The live call screen itself is not shown because it needs a microphone.

## Slide 11: Prototype Performance report/Benchmarking

We tested the prototype the hard way: train on earlier years, predict later ones, and compare with simple guesses. Our harvest-loss estimate ranks districts better than rain alone or a district's own average, and is about level with 'same as last year', which we say plainly. The picture also lists what testing made us fix, the risk-score check against districts that really had bad harvests, and the checks on Gemini. Limits are on the slide: season rain cannot be forecast per district, TimesFM is display only, and language checks still need native speakers. The full numbers are in docs/BENCHMARKS.md and artifacts/benchmarks.

## Slide 12: Additional Details/Future Development (if any)

We say the limits out loud. District rainfall for a whole season cannot be predicted, so we show scenarios. Our harvest model is about as good as 'same as last year', not clearly better. TimesFM did worse than a long-run average, so it is display only. The farm-advice knowledge base (244 entries) was drafted by machine from ICAR, agricultural university and government sources and still needs agronomist review. Next: agronomist and native-speaker review, a test with forecasts made before sowing, and a pilot with real users.

## Slide 13: Provide links to your:

Public repository: github.com/mesaketk/annadrishti. Live product on Cloud Run: the annadrishti run.app address. The 3-minute demo video link is still to be added by the owner.

## Slide 14: How confident, and why

Every district now carries a confidence level. For Rabi 2026-27: 304 high, 148 medium, 283 low, of 735 scored. The level comes from three checks: does the band stay the same when we re-weight the score 500 times, do the model and past El Niño years agree, and were any key inputs estimated. It measures how sensitive the band is to our weighting, not forecast uncertainty. Every action also carries a 'Why' line built from the district's own data.

## Slide 15: How a voice call goes

How a voice call goes, from recorded test calls of the redesigned agent. It opens with the season message and asks about the farm, one question at a time. When the farmer asks what to do, it looks up the district's data and a knowledge base, then explains the step and the reason. In 18 automatic test calls it asked about the farm before advising in 100% of calls, every spoken number traced to data in 100% of turns, and 3 of 3 distress calls were offered helplines with 0 of 15 by mistake. Answers grew from a median of 30 to 38.5 words. These were text-in tests with spoken answers; no human raters yet.

## Slide 16: Thank you

Thank you. Team Sangam: Arulsrinivaasan, Nymisha Herrera Nimmagadda, Saket Kumar. Live product and code links are on the links slide.
