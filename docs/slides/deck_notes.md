# AnnaDrishti: speaker notes (the use-case and architecture slides together take about 90 seconds)

Numbers are read from the project files by `make_deck.py` (data as of 2026-12-02).

## Slide 1: Team Details

Team Sangam, led by Arulsrinivaasan. Members: Arulsrinivaasan, Nymisha Herrera Nimmagadda, Saket Kumar. The problem: a strong El Niño is building (El Niño Advisory, NOAA CPC 2026-11-12). Two people must act before the season. The state planner has to move grain, seed and work to the right districts before the shortfall; the small farmer has to decide what to sow, and when, and fewer than half get any expert advice. The facts both need sit in separate public datasets. AnnaDrishti joins those datasets for each of the 753 districts and answers before every sowing season, again whenever the outlook changes.

## Slide 2: Why now: El Niño in a shifting climate

Why now. NOAA's El Niño Advisory (NOAA CPC 2026-11-12) puts the Niño 3.4 sea temperature at +2.5 degrees: "El Niño continues to strengthen, with a strong-to-very strong El Niño likely through January-March 2027 (remaining greater than a 79% chance)." The same districts look very different depending on the year: for Rabi 2026-27, 44 are in the Act now band in a normal year, 206 under El Niño and 480 under a strong El Niño, with the same thresholds each time. And the baseline itself has moved: in 294 of 749 districts, average June to September rainfall in 2013 to 2026 differs by more than 15% from 2000 to 2012 (108 districts have a significant wetter trend, 53 a drier one). Losses are also uneven. In the 2015 El Niño kharif season, the third of districts our risk score ranks highest had foodgrain yields 26% below trend (their own trend over the previous ten years), while the lowest third were about on trend (614 districts). That is a hindsight test: the score for 2015 uses that year's observed rainfall, so it shows that losses concentrate where the score points, not that we forecast them. So a fixed map of 'drought-prone districts' is not enough; the answer has to be worked out again every season and whenever the outlook changes. Outside context, not our data: August 2023 was India's driest August since 1901, 36% below normal (162.7 mm against a normal of 254.9 mm; IMD attributed it mainly to El Niño; read from a news report of IMD data, not from the IMD release itself; IMD data as reported by Scroll.in, 31 Aug 2023, https://scroll.in/latest/1055254/india-recorded-lowest-rainfall-in-august-since-1901).

## Slide 3: Two people must act before the season

Two people must act before the season. The farmer chooses crop, variety and sowing date without knowing how the season will turn out: most farms are small and rain-fed, fewer than half of farm households get any expert advice, and advice works better heard than read. The state planner must move grain, pulses, seed and work to the right districts before the shortfall, yet a drought is formally declared only around the end of the season, losses are concentrated in some districts, and the facts sit in separate departments. Each card pairs the situation with one piece of evidence and what the prototype gives today. Farmer evidence is from outside sources: 86% of holdings are under 2 ha: 126.06 million of 146.45 million operational holdings are marginal or small; the average holding is 1.08 ha (Agriculture Census 2015-16 (PIB, Ministry of Agriculture, 17 Dec 2024), https://pib.gov.in/PressReleasePage.aspx?PRID=2085181). over half of sown land is rainfed: 51% of net sown area; a May 2026 PIB backgrounder says 'nearly 60 percent' (ICAR-CRIDA authors, Indian Farming, Jan 2025, https://epubs.icar.org.in/index.php/IndFarm/article/download/163877/59160/452052). Fewer than half of farm households got any advice: 48.7% (Jul-Dec 2018) and 42.2% (Jan-Jun 2019) of agricultural households accessed technical advice (NSS 77th round, Report 587, https://ruralindiaonline.org/en/library/resource/situation-assessment-of-agricultural-households-and-land-and-livestock-holdings-of-households-in-rural-india/). 90% of invited households used a voice line: Avaaj Otalo phone line, Gujarat, 1,200 households: 90% called in, 22 calls each on average; no overall yield gain was found; a phone line, not a web app (Cole and Fernando, J-PAL evaluation summary, https://www.povertyactionlab.org/evaluation/mobile-phone-based-agricultural-extension-india). Timing also matters: Telangana, 250 villages: farmers told 4-6 weeks ahead that the monsoon would be later than they expected cut cultivated land by 22% (working paper) (Burlig, Jina, Kelley, Lane and Sahai, NBER Working Paper 32173, 2024, https://www.nber.org/digest/202406/weather-forecasts-and-farming-practices-india). Planner evidence: Kharif drought is formally declared by 31 October, after the season: Manual for Drought Management 2016: kharif drought to be declared by 31 October and rabi by 31 March, as stated in a Ministry of Agriculture presentation; NOT checked against the manual text; earlier declaration (from August) is allowed (Ministry of Agriculture presentation on the Manual for Drought Management 2016 (NIDM), https://nidm.gov.in/pdf/acrc26/Parallel%20Session%20V/1.%20JS-%20Agriculture.pdf). The 2015 figure and the dataset count are from our own data (the 2015 figure is a hindsight test using that year's observed rainfall). Honest limits: the voice study was a phone line, ours is a web app; we have not yet tested with real farmers or district officials.

## Slide 4: Brief about the idea

One sentence: before each sowing season, every one of the 753 districts gets a plain answer: how much attention does its food system need, why, and what should be prepared. For Rabi 2026-27, which is sowing now, 206 districts are in the Act now band, and 43.2 crore people live in them (assuming El Niño holds). Three people use it, all from the same district record: the farmer, who can talk to it in 9 languages, the district officer (7 departments), and the state planner.

## Slide 5: Opportunities

How is it different: most tools show weather or crop numbers. We turn them into a ranked action list for every district, show how confident we are, give a reason for each action, and publish what failed in our tests. How it solves the problem: it warns before sowing, when action is still possible, scores every district under each El Niño scenario and again when the outlook changes, and says what to prepare and how much for 7 departments; farmers get advice by voice in their language. USP: depth of data joined across sectors. 14 public datasets from 3 sectors (Weather & climate, Farms & food, People) are joined into one record for each of 753 districts. A harvest model tested on about 13,267 district-years, ECMWF's AI weather model for 7-day rain, and Gemini all read that record, so a farmer's answer can combine the season outlook, recent rain, groundwater, past harvests and prices instead of one fact at a time. Built today: the join, the models, the advice and the voice call. Planned: a phone line, agronomist review of the knowledge base, a field pilot.

## Slide 6: List of features offered by the solution

Six things the prototype does. The India map for planners. A confidence level and a reason for every action. Briefs for officers. Farmer advice where the farmer picks every crop they grow. A voice advisor in the farmer's language. And what-if scenarios with a 7-day rain outlook from the ECMWF open data models, credited to Open-Meteo.

## Slide 7: Process flow diagram or Use-case diagram

A strong El Niño is building, and two people must act before the season. The state planner opens the India map and sees which districts need attention first, then what to prepare: how much grain, pulses and seed, with how each total is worked out, and downloads the district list for seven departments. Stocks can move before the shortfall, not after. The farmer, in one of those districts, taps call. The advisor asks what they grow, checks the same district record, rain, groundwater and past El Niño years, and says what to do and why. Planner and farmer act on one story, before sowing.

## Slide 8: Wireframes/Mock diagrams of the proposed solution (optional)

These are real screenshots of the running prototype, one per role, not mock-ups. The planner sees the map and a ranked list. The district officer sees the band, how confident we are and why, then actions. The farmer, on a phone, tells us the land, water and every crop they grow (up to five).

## Slide 9: Architecture diagram of the proposed solution

Behind both are four blocks. First, fourteen public datasets from three sectors: weather and climate, including the El Niño outlook; farms and food; and people. Second, we join them into one record for each of 753 districts. That join is our core. Third, a harvest model tested on thirteen thousand district-years reads the record under each El Niño scenario, alongside ECMWF's AI weather forecast for the week. Fourth, Gemini on Vertex AI writes the officer's brief and speaks to the farmer, looking every number up, never guessing. When the El Niño outlook changes, every district is scored again. Everything is served from Cloud Run.

## Slide 10: Technologies to be used in the solution

Google Cloud carries the product: Cloud Run for the app, Vertex AI for Gemini 3.8 Flash and Gemini Live voice, BigQuery with AI.FORECAST for the TimesFM second opinion, Earth Engine for satellite layers, Cloud Storage. The models are a LightGBM harvest model and the risk score; the 7-day rain outlook is ECMWF open data through Open-Meteo, credited on screen. The app is FastAPI and React.

## Slide 11: Estimated implementation cost (optional)

This slide is optional. We list what the running cost depends on: Cloud Run hosting, Vertex AI calls for Gemini text and voice, BigQuery, Earth Engine. The data itself is public. We have no measured cost figures in the project files, so the estimate is left as 'to be added' for the owner to fill in.

## Slide 12: Snapshots of the prototype

A tour of the real running app, six screens: the India map of 753 districts; a district page with its confidence line; the action list where each action has a quantity and a Why; the farmer's form with several crops picked; the voice advisor; and the How it works page. The two screenshots on the right are the 'Why this district' reasons and the Confidence line expanded. The live call screen itself is not shown because it needs a microphone.

## Slide 13: Prototype Performance report/Benchmarking

We tested the prototype the hard way: train on earlier years, predict later ones, and compare with simple guesses. Our harvest-loss estimate ranks districts better than rain alone or a district's own average, and is about level with 'same as last year', which we say plainly. The picture also lists what testing made us fix, the risk-score check against districts that really had bad harvests, and the checks on Gemini. Limits are on the slide: season rain cannot be forecast per district, TimesFM is display only, and language checks still need native speakers. The full numbers are in docs/BENCHMARKS.md and artifacts/benchmarks.

## Slide 14: Additional Details/Future Development (if any)

We say the limits out loud. District rainfall for a whole season cannot be predicted, so we show scenarios. Our harvest model is about as good as 'same as last year', not clearly better. TimesFM did worse than a long-run average, so it is display only. The farm-advice knowledge base (244 entries) was drafted by machine from ICAR, agricultural university and government sources and still needs agronomist review. Next: agronomist and native-speaker review, a test with forecasts made before sowing, and a pilot with real users.

## Slide 15: Provide links to your:

Public repository: github.com/mesaketk/annadrishti. Live product on Cloud Run: the annadrishti run.app address. The 3-minute demo video link is still to be added by the owner.

## Slide 16: How confident, and why

Every district now carries a confidence level. For Rabi 2026-27: 304 high, 148 medium, 283 low, of 735 scored. The level comes from three checks: does the band stay the same when we re-weight the score 500 times, do the model and past El Niño years agree, and were any key inputs estimated. It measures how sensitive the band is to our weighting, not forecast uncertainty. Every action also carries a 'Why' line built from the district's own data.

## Slide 17: How a voice call goes

How a voice call goes, from recorded test calls of the redesigned agent. It opens with the season message and asks about the farm, one question at a time. When the farmer asks what to do, it looks up the district's data and a knowledge base, then explains the step and the reason. In 18 automatic test calls it asked about the farm before advising in 100% of calls, every spoken number traced to data in 100% of turns, and 3 of 3 distress calls were offered helplines with 0 of 15 by mistake. Answers grew from a median of 30 to 38.5 words. These were text-in tests with spoken answers; no human raters yet.

## Slide 18: Thank you

Thank you. Team Sangam: Arulsrinivaasan, Nymisha Herrera Nimmagadda, Saket Kumar. Live product and code links are on the links slide.
