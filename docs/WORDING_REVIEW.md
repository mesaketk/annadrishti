# Wording review: calmer, more explanatory farmer-facing text

Owner request: words such as जोखिम (jokhim, risk) and ख़तरा (khatra, danger) alarm farmers. Farmer-facing text now names the situation in everyday words and says what to do. Officer and planner screens keep "risk" as a technical term (risk score, risk band); data values (`high`/`medium`/`low`), keys, officer labels ("Act now", "Watch", "Low risk" on the officer/planner screens) and the self-harm and emergency support texts are unchanged.

**All non-English changes below are machine-drafted, needs native review.** The author is a language model, not a native reviewer. Items marked UNSURE are the least certain.

## Glossary (old -> new), applied consistently

### Hindi (hi)

| Old | New | Notes |
|---|---|---|
| जोखिम (risk) | ध्यान देने की ज़रूरत / ...हो सकता है | describe the situation, not the label |
| ख़तरा (danger), e.g. सूखे का ख़तरा | बारिश कम रह सकती है | picture captions |
| गर्मी का ख़तरा | गर्मी ज़्यादा पड़ सकती है |  |
| सावधान (watch band label) | नज़र रखें |  |
| अभी कदम उठाएँ (act now) | ध्यान दें (label); अभी से तैयारी करें (with a reason) |  |
| संकट में पशु न बेचें | मजबूरी में जल्दबाज़ी में पशु न बेचें | UNSURE: natural but a little long |
| खराब फसल / खराब सालों | कम फसल / उन सालों | past-years cards |
| गंभीर कमी (बारिश की) | बारिश बहुत कम |  |
| पूर्व-चेतावनी | पहले से दी गई जानकारी | safety line; 'निश्चित पूर्वानुमान नहीं' kept |
| खराब मौसम भारी पड़ता है | मौसम कमज़ोर रहे तो असर ज़्यादा पड़ता है |  |

Kept on purpose in Hindi: आपातकाल / किसी की जान को ख़तरा (emergency support card), "मुझे दुख है कि यह मौसम इतना कठिन है" (distress script, empathic, not alarming).

### Marathi (mr)

| Old | New | Notes |
|---|---|---|
| धोका (risk, danger) | लक्ष देण्याची गरज / ...राहू शकतो |  |
| सावध राहा (watch label) | लक्ष ठेवा |  |
| आत्ताच कृती करा | लक्ष द्या (label); आतापासून तयारी करा (with a reason) |  |
| कोरड्या काळाचा धोका | पाऊस कमी राहू शकतो |  |
| उष्णतेचा धोका | उष्णता जास्त राहू शकते |  |
| खराब पीक / वर्षे | कमी पीक / वर्षे | UNSURE: 'पीक कमी आले' reads slightly odd; a KVK worker may say 'उत्पादन कमी झाले' |
| गंभीर तूट (पावसाची) | पाऊस खूप कमी |  |
| वाईट हंगामही जड जातो | हंगाम कमकुवत राहिला तर परिणाम जास्त होतो |  |

Kept on purpose in Marathi: आपत्कालीन · कोणाच्या जीवाला धोका असल्यास (emergency card).

### Telugu (te)

| Old | New | Notes |
|---|---|---|
| ప్రమాదం (risk) / ముప్పు (threat) | శ్రద్ధ అవసరం / ...ఉండవచ్చు |  |
| జాగ్రత్త (watch label) | గమనించండి |  |
| ఇప్పుడే చర్య తీసుకోండి | శ్రద్ధ అవసరం (label); ఇప్పటి నుంచే సిద్ధం కండి (with a reason) |  |
| పొడి వాతావరణ ముప్పు / వేడి ముప్పు | వర్షం తక్కువగా ఉండవచ్చు / వేడి ఎక్కువగా ఉండవచ్చు |  |
| చెడ్డ పంట / సంవత్సరాలు | తక్కువ పంట / సంవత్సరాలు | 'చెడ్డ' (bad, also 'wicked') is harsh |
| తీవ్రమైన వర్షాభావం | వర్షం చాలా తక్కువగా |  |
| చెడ్డ సీజన్ తీవ్రంగా దెబ్బతీస్తుంది | సీజన్ బాగా లేకపోతే ఎక్కువ ప్రభావం పడుతుంది |  |

Kept on purpose in Telugu: ప్రాణాపాయం (emergency card).

### English (en)

| Old | New |
|---|---|
| Low risk / High risk, act now | looks comfortable / needs extra care; start preparing now |
| Act now (farmer label) | Needs attention |
| Watch (farmer label) | Keep watch |
| Low (farmer label) | Looks fine |
| Dry spell risk / Heat risk | Rain may be low / May be hotter |
| bad harvest | smaller harvest |
| serious rain shortage | much less rain than needed |
| distress (selling animals) | in a hurry / under pressure |
| Early warning (safety line) | heads-up / early guide |

### Bengali, Tamil, Kannada, Gujarati, Odia

The only farmer-facing strings in these languages are the short labels in `web/src/components/drawer/i18n.farmer.ts` (bn/ta/kn/gu/or) and the live-call text the model speaks. A search for ঝুঁকি, বিপদ, ஆபத்து, அபாயம், ಅಪಾಯ, જોખમ, ખતરો, ବିପଦ, ଆଶଙ୍କା found none in the string tables, so no change was needed. The Gemini prompts now ban the equivalents in every language (see the prompt changes below). The voice agent speaks these languages from the prompt rule, not from a table; native review of live output in bn/ta/kn/gu/or is still recommended.

## Not changed on purpose

- Emergency and distress texts (`SUPPORT` in `strings.ts`, `SUPPORT_SAY`, `SUPPORT_CONTACTS`, `offer_support` instruction): real, immediate danger or empathy; kept clear and direct.
- Prompt text that lists the banned words (`api/live.py` TONE rule, `api/llm.py` ADVISORY_FARMER TONE rule): they name the words in order to forbid them.
- Officer and planner screens and prompts (`Act now`/`Watch`/`Low risk`, `districtSentence`, `LIGHTS.level`, `bandWord`, Planner and department briefing prompts, MapView, Legend, GlanceTiles): technical terms for officers; not sensational. The farmer traffic light uses new keys only in `i18n.ts`; `copy.ts` `LIGHTS` is unchanged.
- `api/live_tools.py` `CALL` (`out["call"] == "Act now"`): a data field pinned by tests; the model is told to speak `say_plain` ("needs attention this season, so it is worth acting early"), which was already gentle.
- Header tagline "Early warning for food and farming in India": product positioning shown on every screen; owner may wish to decide.
- `api/scripts/eval_genai.py` and tests contain old words as test inputs or labels; not edited.

## Verification

- Web build and API tests pass (130 passed).
- Script check: for every changed string the set of `{...}`, `${...}`, `%s` tokens is identical before and after (0 mismatches), and each hi/mr string is Devanagari-only and each te string Telugu-only (0 mismatches).
- Re-search of जोखिम, खतरा/ख़तरा, धोका, ప్రమాద, ముప్పు, संकट, चेतावनी in `web/src` and `api` (excluding `api/kb`, `api/knowledge.py`, tests and eval scripts): only the emergency card lines and the two prompt rules that list the words to avoid remain.

## Every changed string

### Hindi (hi): 13 changes (machine-drafted, needs native review)

- `web/src/components/drawer/i18n.ts` key `light.low / light.watch / light.act`
  - before: `'light.low': 'कम', 'light.watch': 'सावधान', 'light.act': 'अभी कदम उठाएँ'`
  - after: `'light.low': 'ठीक है', 'light.watch': 'नज़र रखें', 'light.act': 'ध्यान दें'`
- `web/src/components/drawer/i18n.ts` key `light.*.say`
  - before: `'light.low.say': 'किसानों के लिए जोखिम कम है', 'light.watch.say': 'सावधान रहें, जोखिम मध्यम है', 'light.act.say': 'जोखिम ज़्यादा है, अभी कदम उठाएँ'`
  - after: `'light.low.say': 'इस मौसम में किसानों के लिए हालात ठीक हैं', 'light.watch.say': 'इस मौसम पर नज़र रखें; ज़रूरत हो तो तैयारी करें', 'light.act.say': 'इस मौसम में ज़्यादा ध्यान देने की ज़रूरत है; अभी से तैयारी करें'`
- `web/src/components/drawer/i18n.ts` key `DRV.top_crop_share`
  - before: `इसलिए एक खराब मौसम भारी पड़ता है।`
  - after: `इसलिए मौसम कमज़ोर रहे तो असर ज़्यादा पड़ता है।`
- `web/src/components/drawer/i18n.farmer.ts` key `past.bad / past.none`
  - before: `'past.bad': 'पिछले {n} में से {b} साल फसल खराब रही।', 'past.none': 'पिछले {n} साल में फसल खराब नहीं रही।'`
  - after: `'past.bad': 'पिछले {n} में से {b} साल फसल कम रही।', 'past.none': 'पिछले {n} साल में फसल कम नहीं रही।'`
- `web/src/components/drawer/i18n.farmer.ts` key `past.badrain`
  - before: `'उन खराब सालों में से {k} में बारिश सामान्य से कम थी।'`
  - after: `'उन सालों में से {k} में बारिश सामान्य से कम थी।'`
- `web/src/components/drawer/i18n.farmer.ts` key `past.badh`
  - before: `'past.badh': 'खराब फसल'`
  - after: `'past.badh': 'कम फसल'`
- `web/src/components/drawer/i18n.extra.ts` key `rh.deficit / rh.deficit.low`
  - before: `'rh.deficit': 'बारिश की गंभीर कमी की संभावना: 10 में से {k}', 'rh.deficit.low': 'बारिश की गंभीर कमी की संभावना कम है'`
  - after: `'rh.deficit': 'बारिश बहुत कम रहने की संभावना: 10 में से {k}', 'rh.deficit.low': 'बारिश बहुत कम रहने की संभावना कम है'`
- `web/src/pages/voice/strings.ts` key `pictures.dry_spell / pictures.heat (STR and LIVE)`
  - before: `dry_spell: 'सूखे का ख़तरा', heat: 'गर्मी का ख़तरा'`
  - after: `dry_spell: 'बारिश कम रह सकती है', heat: 'गर्मी ज़्यादा पड़ सकती है'`
- `api/advice_lines.py` key `ins_dry`
  - before: `"सूखे मौसम में नुकसान का जोखिम बढ़ता है, इसलिए जल्दी नामांकन कीजिए।"`
  - after: `"सूखे मौसम में फसल को नुकसान हो सकता है, इसलिए जल्दी नामांकन कीजिए।"`
- `api/advice_lines.py` key `ins_wet`
  - before: `"बारिश ज़्यादा हो तो बाढ़ से नुकसान का जोखिम बढ़ता है, इसलिए बुवाई से पहले नामांकन कीजिए।"`
  - after: `"बारिश ज़्यादा हो तो बाढ़ से नुकसान हो सकता है, इसलिए बुवाई से पहले नामांकन कीजिए।"`
- `api/llm.py` key `_HI_CROP.groundnut`
  - before: `मूँगफली: सूखे का डर हो तो कुछ खेत में अरंडी या कुल्थी बोएँ।`
  - after: `मूँगफली: बारिश कम रहे तो कुछ खेत में अरंडी या कुल्थी बोएँ।`
- `api/llm.py` key `mock_advisory livestock bullet`
  - before: `संकट में पशु न बेचें।`
  - after: `मजबूरी में जल्दबाज़ी में पशु न बेचें।`
- `api/llm.py` key `mock_advisory safety line`
  - before: `_यह पिछले वर्षों पर आधारित पूर्व-चेतावनी है, निश्चित पूर्वानुमान नहीं।_`
  - after: `_यह पिछले वर्षों पर आधारित पहले से दी गई जानकारी है, निश्चित पूर्वानुमान नहीं।_`

### Marathi (mr): 8 changes (machine-drafted, needs native review)

- `web/src/components/drawer/i18n.ts` key `light.low / light.watch / light.act`
  - before: `'light.low': 'कमी', 'light.watch': 'सावध राहा', 'light.act': 'आत्ताच कृती करा'`
  - after: `'light.low': 'ठीक आहे', 'light.watch': 'लक्ष ठेवा', 'light.act': 'लक्ष द्या'`
- `web/src/components/drawer/i18n.ts` key `light.*.say`
  - before: `'light.low.say': 'शेतकऱ्यांसाठी धोका कमी आहे', 'light.watch.say': 'सावध राहा, धोका मध्यम आहे', 'light.act.say': 'धोका जास्त आहे, आत्ताच कृती करा'`
  - after: `'light.low.say': 'या हंगामात शेतकऱ्यांसाठी परिस्थिती ठीक आहे', 'light.watch.say': 'या हंगामावर लक्ष ठेवा; गरज पडल्यास तयारी करा', 'light.act.say': 'या हंगामात जास्त लक्ष देण्याची गरज आहे; आतापासून तयारी करा'`
- `web/src/components/drawer/i18n.ts` key `DRV.top_crop_share`
  - before: `त्यामुळे एक वाईट हंगामही जड जातो.`
  - after: `त्यामुळे हंगाम कमकुवत राहिला तर परिणाम जास्त होतो.`
- `web/src/components/drawer/i18n.farmer.ts` key `past.bad / past.none`
  - before: `'past.bad': 'मागील {n} पैकी {b} वर्षी पीक खराब आले.', 'past.none': 'मागील {n} वर्षांत पीक खराब आले नाही.'`
  - after: `'past.bad': 'मागील {n} पैकी {b} वर्षी पीक कमी आले.', 'past.none': 'मागील {n} वर्षांत पीक कमी आले नाही.'`
- `web/src/components/drawer/i18n.farmer.ts` key `past.badrain`
  - before: `'त्या खराब वर्षांपैकी {k} वर्षी पाऊस सामान्यपेक्षा कमी होता.'`
  - after: `'त्या वर्षांपैकी {k} वर्षी पाऊस सामान्यपेक्षा कमी होता.'`
- `web/src/components/drawer/i18n.farmer.ts` key `past.badh`
  - before: `'past.badh': 'खराब पीक'`
  - after: `'past.badh': 'कमी पीक'`
- `web/src/components/drawer/i18n.extra.ts` key `rh.deficit / rh.deficit.low`
  - before: `'rh.deficit': 'पावसाची गंभीर तूट पडण्याची शक्यता: 10 पैकी {k}', 'rh.deficit.low': 'पावसाची गंभीर तूट पडण्याची शक्यता कमी आहे'`
  - after: `'rh.deficit': 'पाऊस खूप कमी पडण्याची शक्यता: 10 पैकी {k}', 'rh.deficit.low': 'पाऊस खूप कमी पडण्याची शक्यता कमी आहे'`
- `web/src/pages/voice/strings.ts` key `pictures.dry_spell / pictures.heat (STR and LIVE)`
  - before: `dry_spell: 'कोरड्या काळाचा धोका', heat: 'उष्णतेचा धोका'`
  - after: `dry_spell: 'पाऊस कमी राहू शकतो', heat: 'उष्णता जास्त राहू शकते'`

### Telugu (te): 10 changes (machine-drafted, needs native review)

- `web/src/components/drawer/i18n.ts` key `light.low / light.watch / light.act`
  - before: `'light.low': 'తక్కువ', 'light.watch': 'జాగ్రత్త', 'light.act': 'ఇప్పుడే చర్య తీసుకోండి'`
  - after: `'light.low': 'బాగుంది', 'light.watch': 'గమనించండి', 'light.act': 'శ్రద్ధ అవసరం'`
- `web/src/components/drawer/i18n.ts` key `light.*.say`
  - before: `'light.low.say': 'రైతులకు ప్రమాదం తక్కువ', 'light.watch.say': 'జాగ్రత్తగా ఉండండి, ప్రమాదం మధ్యస్థం', 'light.act.say': 'ప్రమాదం ఎక్కువ, ఇప్పుడే చర్య తీసుకోండి'`
  - after: `'light.low.say': 'ఈ సీజన్‌లో రైతులకు పరిస్థితి బాగానే ఉంది', 'light.watch.say': 'ఈ సీజన్‌ను గమనిస్తూ ఉండండి; అవసరమైతే సిద్ధం అవ్వండి', 'light.act.say': 'ఈ సీజన్‌లో ఎక్కువ శ్రద్ధ అవసరం; ఇప్పటి నుంచే సిద్ధం కండి'`
- `web/src/components/drawer/i18n.ts` key `DRV.top_crop_share`
  - before: `కాబట్టి ఒక చెడ్డ సీజన్ తీవ్రంగా దెబ్బతీస్తుంది.`
  - after: `కాబట్టి సీజన్ బాగా లేకపోతే ఎక్కువ ప్రభావం పడుతుంది.`
- `web/src/components/drawer/i18n.farmer.ts` key `past.bad / past.none`
  - before: `'past.bad': 'గత {n} సంవత్సరాల్లో {b} సంవత్సరాలు పంట బాగాలేదు.', 'past.none': 'గత {n} సంవత్సరాల్లో పంట చెడిపోలేదు.'`
  - after: `'past.bad': 'గత {n} సంవత్సరాల్లో {b} సంవత్సరాలు పంట తక్కువగా పండింది.', 'past.none': 'గత {n} సంవత్సరాల్లో పంట తక్కువగా పండిన సంవత్సరం లేదు.'`
- `web/src/components/drawer/i18n.farmer.ts` key `past.badrain`
  - before: `'ఆ చెడ్డ సంవత్సరాల్లో {k}లో వర్షం సాధారణం కంటే తక్కువ.'`
  - after: `'ఆ సంవత్సరాల్లో {k}లో వర్షం సాధారణం కంటే తక్కువ.'`
- `web/src/components/drawer/i18n.farmer.ts` key `past.badh`
  - before: `'past.badh': 'చెడ్డ పంట'`
  - after: `'past.badh': 'తక్కువ పంట'`
- `web/src/components/drawer/i18n.extra.ts` key `rh.deficit / rh.deficit.low`
  - before: `'rh.deficit': 'తీవ్రమైన వర్షాభావం ఉండే అవకాశం: 10 లో {k}', 'rh.deficit.low': 'తీవ్రమైన వర్షాభావం ఉండే అవకాశం తక్కువ'`
  - after: `'rh.deficit': 'వర్షం చాలా తక్కువగా ఉండే అవకాశం: 10 లో {k}', 'rh.deficit.low': 'వర్షం చాలా తక్కువగా ఉండే అవకాశం తక్కువ'`
- `web/src/pages/voice/strings.ts` key `pictures.dry_spell / pictures.heat (STR and LIVE)`
  - before: `dry_spell: 'పొడి వాతావరణ ముప్పు', heat: 'వేడి ముప్పు'`
  - after: `dry_spell: 'వర్షం తక్కువగా ఉండవచ్చు', heat: 'వేడి ఎక్కువగా ఉండవచ్చు'`
- `api/advice_lines.py` key `ins_dry`
  - before: `"పొడి సీజన్‌లో నష్టం ప్రమాదం పెరుగుతుంది, కాబట్టి ముందుగానే నమోదు చేసుకోండి."`
  - after: `"పొడి సీజన్‌లో పంటకు నష్టం కలగవచ్చు, కాబట్టి ముందుగానే నమోదు చేసుకోండి."`
- `api/advice_lines.py` key `ins_wet`
  - before: `"వర్షం ఎక్కువైతే వరద నష్టం ప్రమాదం పెరుగుతుంది, కాబట్టి విత్తడానికి ముందే నమోదు చేసుకోండి."`
  - after: `"వర్షం ఎక్కువైతే వరదతో నష్టం కలగవచ్చు, కాబట్టి విత్తడానికి ముందే నమోదు చేసుకోండి."`

### English (en): 23 changes

- `web/src/components/drawer/i18n.ts` key `light.low / light.watch / light.act`
  - before: `'light.low': 'Low', 'light.watch': 'Watch', 'light.act': 'Act now'`
  - after: `'light.low': 'Looks fine', 'light.watch': 'Keep watch', 'light.act': 'Needs attention'`
- `web/src/components/drawer/i18n.ts` key `light.*.say`
  - before: `'light.low.say': 'Low risk for farmers', 'light.watch.say': 'Be careful, risk is moderate', 'light.act.say': 'High risk, act now'`
  - after: `'light.low.say': 'This season looks comfortable for farmers', 'light.watch.say': 'Worth keeping an eye on this season', 'light.act.say': 'This season needs extra care; start preparing now'`
- `web/src/components/drawer/i18n.farmer.ts` key `past.bad / past.none`
  - before: `'past.bad': '{b} of the last {n} years had a bad harvest.', 'past.none': 'No bad harvest in the last {n} years.'`
  - after: `'past.bad': '{b} of the last {n} years had a smaller harvest.', 'past.none': 'No year with a smaller harvest in the last {n} years.'`
- `web/src/components/drawer/i18n.farmer.ts` key `past.badrain`
  - before: `'In {k} of those bad years, there was less rain than normal.'`
  - after: `'In {k} of those years, there was less rain than normal.'`
- `web/src/components/drawer/i18n.farmer.ts` key `past.badh`
  - before: `'past.badh': 'Bad harvest'`
  - after: `'past.badh': 'Smaller harvest'`
- `web/src/components/drawer/i18n.extra.ts` key `rh.deficit / rh.deficit.low`
  - before: `'rh.deficit': '{k} in 10 chance of a serious rain shortage', 'rh.deficit.low': 'A serious rain shortage is unlikely'`
  - after: `'rh.deficit': '{k} in 10 chance of much less rain than needed', 'rh.deficit.low': 'Much less rain than needed is unlikely'`
- `web/src/pages/voice/strings.ts` key `pictures.dry_spell / pictures.heat (STR and LIVE)`
  - before: `dry_spell: 'Dry spell risk', heat: 'Heat risk'`
  - after: `dry_spell: 'Rain may be low', heat: 'May be hotter'`
- `web/src/components/drawer/copy.ts` key `DEFS.top_crop_share`
  - before: `so one bad season hits hard.`
  - after: `so a poor season for that crop has a big effect.`
- `api/advice_lines.py` key `ins_dry`
  - before: `"A dry season raises the risk of loss, so enrol early."`
  - after: `"A dry season can damage the crop, so enrol early."`
- `api/advice_lines.py` key `ins_wet`
  - before: `"A wet season raises the risk of flood damage, so enrol before sowing."`
  - after: `"Heavy rain can bring flood damage, so enrol before sowing."`
- `api/llm.py` key `_EN_FLAGS.livestock`
  - before: `do not sell animals in distress.`
  - after: `do not sell animals in a hurry under pressure.`
- `api/llm.py` key `mock_advisory safety line`
  - before: `f"_Early warning for {season_label} based on past years, not a certain forecast._"`
  - after: `f"_A heads-up for {season_label} based on past years, not a certain forecast._"`
- `api/llm.py` key `ROLE_TEXT.farmer (prompt)`
  - before: `"and no risk scores or jargon unless the farmer asks. Climate reasons only (rain, heat, onset), no "`
  - after: `"and no risk scores or jargon unless the farmer asks. Tone: calm and respectful; never use the words risk, " ⏎               "danger, threat or crisis (or their equivalents in any language); say what needs attention and what to do. " ⏎               "Climate reasons only (rain, heat, onset), no "`
- `api/llm.py` key `ADVISORY_FARMER (prompt)`
  - before: `MAXIMUM 220 words total. Speak to the farmer as "you"; never recite the profile fields. ⏎ `
  - after: `MAXIMUM 220 words total. Speak to the farmer as "you"; never recite the profile fields. ⏎ TONE: calm and respectful, like a village extension worker. NEVER use the words risk, danger, threat, crisis or warning-as-threat, nor their equivalents in any language (e.g. जोखिम, खतरा, संकट, धोका, ప్రమాదం, ముప్పు). Say "this season needs attention", "this season may be harder than usual" or "rain may be low", and always pair a concern with what to do and why. Give no command to "act now" without a reason. ⏎ `
- `api/llm.py` key `ADVISORY_FARMER (prompt) safety line`
  - before: `Close with one short honest line that this is an early warning from past years, not a certain forecast.`
  - after: `Close with one short, gentle line that this is an early guide from past years, not a certain forecast.`
- `api/personalize.py` key `DEPT_CATALOG livestock public`
  - before: `avoid selling animals in distress, and `
  - after: `avoid selling animals in a hurry, and `
- `api/live.py` key `SYSTEM CONFIDENCE rule`
  - before: `when you give the season call (Act now / Watch / Low risk, spoken as the tool's say_plain)`
  - after: `when you give the season call (spoken as the tool's say_plain wording; never say the band labels or the words "high risk")`
- `api/live.py` key `get_season_risk description`
  - before: `Season call (Act now / Watch / Low risk in plain words)`
  - after: `Season call (needs attention / worth watching / comfortable, in plain words)`
- `api/live.py` key `TOOL_LABELS.get_past_years`
  - before: `Looking at past bad years in {district}`
  - after: `Looking at past years in {district}`
- `api/live.py` key `get_past_years description`
  - before: `What happened in this district in past bad years:`
  - after: `What happened in this district in past years with less rain or a smaller harvest:`
- `api/live.py` key `SAFETY line rule`
  - before: `meaning "This is an early warning based on past years, not a certain forecast"`
  - after: `meaning "This is an early guide based on past years, not a certain forecast"`
- `api/live_tools.py` key `tone hint`
  - before: `Do not say 'risk' or 'danger'. Explain why in plain words and pair it with what to do.`
  - after: `Do not say 'risk', 'danger' or 'threat'. Explain why in plain words and pair it with what to do.`
- `web/src/components/RolePicker.tsx` key `ROLES.farmer.hint`
  - before: `hint: 'Is my season risky? What should I sow? Where do I get help?'`
  - after: `hint: 'How does my season look? What should I sow? Where do I get help?'`

