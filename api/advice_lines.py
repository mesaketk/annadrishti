"""Reviewed advice lines for the voice endpoint (POST /api/voice/{lgd}, docs/SCHEMA.md Addendum J).

The model NEVER writes advice or numbers. Every sentence a farmer hears is one of the lines below, in en / hi / mr /
te, with `{placeholders}` filled ONLY from district data (season outlook, sowing window, top crops) or constants
(Kisan Call Centre number). Lines are keyed by question_type x season kind x hazard.

REVIEW STATUS: first draft. Wording and agronomy must be reviewed by a KVK / state agriculture department before a
public launch; bump ADVICE_VERSION on every reviewed change. Hindi, Marathi and Telugu need a native-speaker pass.
"""
from __future__ import annotations

import re
from string import Formatter
from typing import Any

from . import data, personalize, seasons

ADVICE_VERSION = "2026-11-draft-1"
LANGS = ("en", "hi", "mr", "te")
QUESTION_TYPES = ("sowing", "water", "insurance", "pest", "price", "other")
KINDS = ("kharif", "rabi")
HAZARDS = ("dry", "heat", "wet", "normal")
KCC_PHONE = "1800-180-1551"
KCC_LABEL = "Kisan Call Centre"

# ------------------------------------------------------------------ line texts (id -> lang -> text)
L: dict[str, dict[str, str]] = {
    "sow_window": {
        "en": "In {district}, the best time to sow {crop} is {sowing_window}.",
        "hi": "{district} में {crop} बोने का सही समय {sowing_window} है।",
        "mr": "{district} मध्ये {crop} पेरणीची योग्य वेळ {sowing_window} आहे.",
        "te": "{district}లో {crop} విత్తడానికి సరైన సమయం {sowing_window}."},
    "sow_by": {
        "en": "Finish sowing {crop} by {sow_by}.",
        "hi": "{crop}: बुवाई {sow_by} तक पूरी कर लीजिए।",
        "mr": "{crop}: पेरणी {sow_by} पर्यंत पूर्ण करा.",
        "te": "{crop} విత్తడం {sow_by} లోగా పూర్తి చేయండి."},
    "sow_on_time": {
        "en": "Sow on time; late sowing lowers the yield.",
        "hi": "समय पर बोइए; देर से बोने पर उपज घटती है।",
        "mr": "वेळेवर पेरणी करा; उशिरा पेरणी केल्यास उत्पादन घटते.",
        "te": "సమయానికి విత్తండి; ఆలస్యంగా విత్తితే దిగుబడి తగ్గుతుంది."},
    "sow_moisture": {
        "en": "Sow only when the soil has enough moisture; do not sow on the first light shower.",
        "hi": "मिट्टी में पूरी नमी हो तभी बोइए; पहली हल्की बारिश पर न बोएँ।",
        "mr": "जमिनीत पुरेसा ओलावा असतानाच पेरणी करा; पहिल्या हलक्या पावसावर पेरू नका.",
        "te": "నేలలో తగినంత తేమ ఉన్నప్పుడే విత్తండి; మొదటి తేలికపాటి వర్షానికే విత్తవద్దు."},
    "rain_less": {
        "en": "Rain in {rain_window} is expected about {rain_gap_pct} percent below normal.",
        "hi": "{rain_window} में बारिश सामान्य से लगभग {rain_gap_pct} प्रतिशत कम रहने का अनुमान है।",
        "mr": "{rain_window} मध्ये पाऊस सामान्यपेक्षा सुमारे {rain_gap_pct} टक्के कमी राहण्याचा अंदाज आहे.",
        "te": "{rain_window}లో వర్షం సాధారణం కంటే సుమారు {rain_gap_pct} శాతం తక్కువగా ఉండవచ్చు."},
    "rain_more": {
        "en": "Rain in {rain_window} is expected about {rain_gap_pct} percent above normal.",
        "hi": "{rain_window} में बारिश सामान्य से लगभग {rain_gap_pct} प्रतिशत ज़्यादा रहने का अनुमान है।",
        "mr": "{rain_window} मध्ये पाऊस सामान्यपेक्षा सुमारे {rain_gap_pct} टक्के जास्त राहण्याचा अंदाज आहे.",
        "te": "{rain_window}లో వర్షం సాధారణం కంటే సుమారు {rain_gap_pct} శాతం ఎక్కువగా ఉండవచ్చు."},
    "rain_normal": {
        "en": "Rain in {rain_window} is expected to be close to normal.",
        "hi": "{rain_window} में बारिश सामान्य के आसपास रहने का अनुमान है।",
        "mr": "{rain_window} मध्ये पाऊस साधारणपणे सामान्य राहण्याचा अंदाज आहे.",
        "te": "{rain_window}లో వర్షం దాదాపు సాధారణంగా ఉండవచ్చు."},
    "heat_warm": {
        "en": "Temperatures in {heat_window} are expected above normal.",
        "hi": "{heat_window} में तापमान सामान्य से ऊपर रहने का अनुमान है।",
        "mr": "{heat_window} मध्ये तापमान सामान्यपेक्षा जास्त राहण्याचा अंदाज आहे.",
        "te": "{heat_window}లో ఉష్ణోగ్రత సాధారణం కంటే ఎక్కువగా ఉండవచ్చు."},
    "dry_variety": {
        "en": "Choose a short-duration or drought-tolerant variety of {crop}; ask your Krishi Vigyan Kendra for seed.",
        "hi": "{crop}: कम अवधि वाली या सूखा सहने वाली किस्म चुनिए; बीज के लिए कृषि विज्ञान केंद्र से पूछिए।",
        "mr": "{crop}: कमी कालावधीची किंवा दुष्काळ सहन करणारी जात निवडा; बियाण्यासाठी कृषी विज्ञान केंद्राला विचारा.",
        "te": "{crop}లో తక్కువ కాలపు లేదా కరువును తట్టుకునే రకాన్ని ఎంచుకోండి; విత్తనాల కోసం కృషి విజ్ఞాన కేంద్రాన్ని అడగండి."},
    "dry_mulch": {
        "en": "Cover the soil with crop residue and make field bunds to hold moisture.",
        "hi": "नमी बचाने के लिए खेत में फसल अवशेष बिछाइए और मेड़बंदी कीजिए।",
        "mr": "ओलावा टिकवण्यासाठी पिकाचे अवशेष पसरवा आणि बांध घाला.",
        "te": "తేమ నిలుపుకోవడానికి పంట అవశేషాలను పరచండి, గట్లు వేయండి."},
    "dry_mixed": {
        "en": "Keep part of the land for pulses or millets; they need less water.",
        "hi": "कुछ खेत में दलहन या मोटा अनाज लगाइए; इन्हें कम पानी चाहिए।",
        "mr": "काही शेतात कडधान्ये किंवा भरड धान्ये लावा; त्यांना कमी पाणी लागते.",
        "te": "కొంత పొలంలో పప్పుధాన్యాలు లేదా చిరుధాన్యాలు వేయండి; వాటికి తక్కువ నీరు చాలు."},
    "heat_early": {
        "en": "Sow early so the crop is not caught by heat in {heat_window}.",
        "hi": "जल्दी बोइए ताकि {heat_window} की गर्मी से फसल बची रहे।",
        "mr": "लवकर पेरा म्हणजे {heat_window} मधील उष्णतेपासून पीक वाचेल.",
        "te": "ముందుగా విత్తండి, అప్పుడు {heat_window}లో వేడి వల్ల పంటకు నష్టం ఉండదు."},
    "heat_variety": {
        "en": "Choose a heat-tolerant variety of {crop}.",
        "hi": "{crop}: गर्मी सहने वाली किस्म चुनिए।",
        "mr": "{crop}: उष्णता सहन करणारी जात निवडा.",
        "te": "{crop}లో వేడిని తట్టుకునే రకాన్ని ఎంచుకోండి."},
    "heat_irrigate": {
        "en": "Keep water for one irrigation at flowering and grain filling.",
        "hi": "फूल आने और दाना भरने के समय एक सिंचाई के लिए पानी बचाकर रखिए।",
        "mr": "फुलोऱ्याच्या आणि दाणे भरण्याच्या वेळी एका पाण्यासाठी पाणी राखून ठेवा.",
        "te": "పూత, గింజ గట్టిపడే సమయంలో ఒక తడికి నీరు ఉంచుకోండి."},
    "wet_drain": {
        "en": "Make drain channels so water does not stand in the field.",
        "hi": "खेत में पानी जमा न हो, इसलिए नालियाँ बनाइए।",
        "mr": "शेतात पाणी साचू नये म्हणून चर काढा.",
        "te": "పొలంలో నీరు నిలవకుండా కాలువలు తీయండి."},
    "wet_seed": {
        "en": "Keep some extra seed ready in case you must sow again after heavy rain.",
        "hi": "भारी बारिश में दोबारा बोना पड़े तो थोड़ा अतिरिक्त बीज तैयार रखिए।",
        "mr": "जोरदार पावसानंतर पुन्हा पेरावे लागल्यास थोडे जादा बियाणे तयार ठेवा.",
        "te": "భారీ వర్షం వల్ల మళ్లీ విత్తాల్సి వస్తే కొంత అదనపు విత్తనం సిద్ధంగా ఉంచండి."},
    "wet_disease": {
        "en": "Wet weather brings disease; check the leaves often and spray only on advice from the Krishi Vigyan Kendra.",
        "hi": "गीले मौसम में रोग बढ़ते हैं; पत्तियाँ देखते रहिए और कृषि विज्ञान केंद्र की सलाह पर ही छिड़काव कीजिए।",
        "mr": "ओलसर हवामानात रोग वाढतात; पाने वारंवार तपासा आणि कृषी विज्ञान केंद्राच्या सल्ल्यानेच फवारणी करा.",
        "te": "తడి వాతావరణంలో తెగుళ్లు పెరుగుతాయి; ఆకులను తరచూ చూడండి, కృషి విజ్ఞాన కేంద్రం సలహా మేరకే పిచికారీ చేయండి."},
    "water_stage": {
        "en": "Irrigate at the critical stages, flowering and grain filling, rather than at fixed intervals.",
        "hi": "तय अंतराल पर नहीं, नाज़ुक अवस्थाओं यानी फूल आने और दाना भरने पर सिंचाई कीजिए।",
        "mr": "ठरावीक अंतराने नाही, तर फुलोरा आणि दाणे भरण्याच्या महत्त्वाच्या टप्प्यांवर पाणी द्या.",
        "te": "నిర్ణీత వ్యవధులలో కాకుండా, పూత మరియు గింజ గట్టిపడే కీలక దశల్లో నీరు పెట్టండి."},
    "water_drip": {
        "en": "Drip or sprinkler irrigation saves water; ask the agriculture office about the PMKSY subsidy.",
        "hi": "ड्रिप या स्प्रिंकलर से पानी बचता है; PMKSY की सब्सिडी के बारे में कृषि कार्यालय से पूछिए।",
        "mr": "ठिबक किंवा तुषार सिंचनाने पाणी वाचते; PMKSY अनुदानाबद्दल कृषी कार्यालयात विचारा.",
        "te": "డ్రిప్ లేదా స్ప్రింక్లర్ వల్ల నీరు ఆదా అవుతుంది; PMKSY సబ్సిడీ గురించి వ్యవసాయ కార్యాలయంలో అడగండి."},
    "water_morning": {
        "en": "Water in the early morning or evening so less is lost to the sun.",
        "hi": "सुबह जल्दी या शाम को पानी दीजिए, धूप में कम पानी उड़ेगा।",
        "mr": "सकाळी लवकर किंवा संध्याकाळी पाणी द्या, उन्हामुळे कमी पाणी वाया जाते.",
        "te": "ఉదయం త్వరగా లేదా సాయంత్రం నీరు పెట్టండి, ఎండకు తక్కువ నీరు పోతుంది."},
    "ins_enrol": {
        "en": "Enrol in crop insurance (PMFBY) before the last date, at your bank or Common Service Centre.",
        "hi": "फसल बीमा (PMFBY) की अंतिम तिथि से पहले अपने बैंक या कॉमन सर्विस सेंटर पर नामांकन कीजिए।",
        "mr": "पीक विमा (PMFBY) साठी अंतिम तारखेपूर्वी तुमच्या बँकेत किंवा कॉमन सर्व्हिस सेंटरवर नोंदणी करा.",
        "te": "పంట బీమా (PMFBY) కోసం చివరి తేదీకి ముందే మీ బ్యాంక్ లేదా కామన్ సర్వీస్ సెంటర్‌లో నమోదు చేసుకోండి."},
    "ins_docs": {
        "en": "Take your land record, Aadhaar and bank passbook.",
        "hi": "ज़मीन का कागज़, आधार और बैंक पासबुक साथ ले जाइए।",
        "mr": "जमिनीचा कागद, आधार आणि बँक पासबुक सोबत घ्या.",
        "te": "భూమి రికార్డు, ఆధార్, బ్యాంక్ పాస్‌బుక్ తీసుకెళ్లండి."},
    "ins_report": {
        "en": "If rain, flood or hail damages the crop, tell your bank or insurer within 72 hours and call 14447.",
        "hi": "बारिश, बाढ़ या ओले से फसल खराब हो तो 72 घंटे के भीतर बैंक या बीमा कंपनी को बताइए और 14447 पर फ़ोन कीजिए।",
        "mr": "पाऊस, पूर किंवा गारपिटीने पीक खराब झाल्यास 72 तासांत बँकेला किंवा विमा कंपनीला कळवा आणि 14447 वर फोन करा.",
        "te": "వర్షం, వరద లేదా వడగండ్లతో పంట దెబ్బతింటే 72 గంటల్లో బ్యాంక్‌కు లేదా బీమా సంస్థకు తెలియజేసి 14447కు కాల్ చేయండి."},
    "ins_dry": {
        "en": "A dry season raises the risk of loss, so enrol early.",
        "hi": "सूखे मौसम में नुकसान का जोखिम बढ़ता है, इसलिए जल्दी नामांकन कीजिए।",
        "mr": "कोरड्या हंगामात नुकसानीची शक्यता वाढते, म्हणून लवकर नोंदणी करा.",
        "te": "పొడి సీజన్‌లో నష్టం ప్రమాదం పెరుగుతుంది, కాబట్టి ముందుగానే నమోదు చేసుకోండి."},
    "ins_wet": {
        "en": "A wet season raises the risk of flood damage, so enrol before sowing.",
        "hi": "बारिश ज़्यादा हो तो बाढ़ से नुकसान का जोखिम बढ़ता है, इसलिए बुवाई से पहले नामांकन कीजिए।",
        "mr": "पाऊस जास्त असल्यास पुरामुळे नुकसानीची शक्यता वाढते, म्हणून पेरणीपूर्वी नोंदणी करा.",
        "te": "వర్షం ఎక్కువైతే వరద నష్టం ప్రమాదం పెరుగుతుంది, కాబట్టి విత్తడానికి ముందే నమోదు చేసుకోండి."},
    "ins_heat": {
        "en": "A hot spell can cut the yield, so enrol early.",
        "hi": "गर्मी की लहर से उपज घट सकती है, इसलिए जल्दी नामांकन कीजिए।",
        "mr": "उष्णतेच्या लाटेमुळे उत्पादन घटू शकते, म्हणून लवकर नोंदणी करा.",
        "te": "వేడిగాలుల వల్ల దిగుబడి తగ్గవచ్చు, కాబట్టి ముందుగానే నమోదు చేసుకోండి."},
    "pest_scout": {
        "en": "Walk the field every few days and look under the leaves for insects and spots.",
        "hi": "हर कुछ दिन में खेत देखिए और पत्तियों के नीचे कीड़े और धब्बे खोजिए।",
        "mr": "दर काही दिवसांनी शेताची पाहणी करा आणि पानांच्या खाली कीड व डाग शोधा.",
        "te": "కొన్ని రోజులకోసారి పొలం చూసి ఆకుల కింద పురుగులు, మచ్చలు ఉన్నాయో చూడండి."},
    "pest_kvk": {
        "en": "Do not spray without advice; show a leaf to the Krishi Vigyan Kendra or call the Kisan Call Centre on {kcc_phone}.",
        "hi": "बिना सलाह के छिड़काव न करें; पत्ती कृषि विज्ञान केंद्र को दिखाइए या किसान कॉल सेंटर {kcc_phone} पर फ़ोन कीजिए।",
        "mr": "सल्ल्याशिवाय फवारणी करू नका; पान कृषी विज्ञान केंद्राला दाखवा किंवा किसान कॉल सेंटर {kcc_phone} वर फोन करा.",
        "te": "సలహా లేకుండా పిచికారీ చేయవద్దు; ఆకును కృషి విజ్ఞాన కేంద్రానికి చూపించండి లేదా కిసాన్ కాల్ సెంటర్ {kcc_phone}కు కాల్ చేయండి."},
    "pest_dry": {
        "en": "Hot, dry weather can bring sucking insects such as aphids and mites.",
        "hi": "गर्म, सूखे मौसम में माहू और मकड़ी जैसे रस चूसने वाले कीट आ सकते हैं।",
        "mr": "उष्ण, कोरड्या हवामानात मावा आणि कोळी यांसारखे रस शोषणारे कीटक येऊ शकतात.",
        "te": "వేడి, పొడి వాతావరణంలో పేనుబంక, మైట్స్ వంటి రసం పీల్చే పురుగులు రావచ్చు."},
    "pest_seed": {
        "en": "Treat the seed before sowing; ask the Krishi Vigyan Kendra which treatment suits {crop}.",
        "hi": "बुवाई से पहले बीज उपचार कीजिए; {crop} के लिए कौन सा उपचार ठीक है, कृषि विज्ञान केंद्र से पूछिए।",
        "mr": "पेरणीपूर्वी बीजप्रक्रिया करा; {crop} साठी कोणती प्रक्रिया योग्य आहे ते कृषी विज्ञान केंद्राला विचारा.",
        "te": "విత్తే ముందు విత్తన శుద్ధి చేయండి; {crop}కు ఏ శుద్ధి సరైనదో కృషి విజ్ఞాన కేంద్రాన్ని అడగండి."},
    "price_mandi": {
        "en": "AnnaDrishti does not have daily market prices; check e-NAM or your nearest mandi.",
        "hi": "अन्नदृष्टि के पास रोज़ के बाज़ार भाव नहीं हैं; e-NAM या नज़दीकी मंडी में देखिए।",
        "mr": "अन्नदृष्टीकडे रोजचे बाजारभाव नाहीत; e-NAM किंवा जवळच्या मंडईत पाहा.",
        "te": "అన్నదృష్టిలో రోజువారీ మార్కెట్ ధరలు లేవు; e-NAM లేదా దగ్గరి మండీలో చూడండి."},
    "price_msp": {
        "en": "For crops with a government support price (MSP), ask at your nearest procurement centre.",
        "hi": "जिन फसलों का सरकारी समर्थन मूल्य (MSP) है, उसके लिए नज़दीकी खरीद केंद्र पर पूछिए।",
        "mr": "ज्या पिकांना सरकारी आधारभूत किंमत (MSP) आहे त्यासाठी जवळच्या खरेदी केंद्रावर विचारा.",
        "te": "ప్రభుత్వ కనీస మద్దతు ధర (MSP) ఉన్న పంటల కోసం దగ్గరి కొనుగోలు కేంద్రంలో అడగండి."},
    "kcc": {
        "en": "Free help in your language: Kisan Call Centre {kcc_phone}.",
        "hi": "अपनी भाषा में मुफ़्त सलाह: किसान कॉल सेंटर {kcc_phone}।",
        "mr": "तुमच्या भाषेत मोफत सल्ला: किसान कॉल सेंटर {kcc_phone}.",
        "te": "మీ భాషలో ఉచిత సలహా: కిసాన్ కాల్ సెంటర్ {kcc_phone}."},
    "other_scope": {
        "en": "AnnaDrishti has this season's rain and crop outlook for {district}.",
        "hi": "अन्नदृष्टि के पास {district} के इस मौसम की बारिश और फसल की जानकारी है।",
        "mr": "अन्नदृष्टीकडे {district} साठी या हंगामाचा पाऊस आणि पिकांची माहिती आहे.",
        "te": "అన్నదృష్టి వద్ద {district}కు ఈ సీజన్ వర్షం మరియు పంటల సమాచారం ఉంది."},
    "other_ask": {
        "en": "You can ask what to sow, or about water, crop insurance or pests.",
        "hi": "आप पूछ सकते हैं: क्या बोएँ, पानी, फसल बीमा या कीट।",
        "mr": "तुम्ही विचारू शकता: काय पेरावे, पाणी, पीक विमा किंवा कीड.",
        "te": "ఏమి విత్తాలి, నీరు, పంట బీమా లేదా పురుగుల గురించి అడగవచ్చు."},
    "outlook_caveat": {
        "en": "This is an outlook based on past years, not a sure forecast.",
        "hi": "यह पिछले वर्षों पर आधारित अनुमान है, पक्का पूर्वानुमान नहीं।",
        "mr": "हा मागील वर्षांवर आधारित अंदाज आहे, खात्रीशीर अंदाज नाही.",
        "te": "ఇది గత సంవత్సరాల ఆధారంగా అంచనా, ఖచ్చితమైన సూచన కాదు."},
}

# ------------------------------------------------------------------ recipes: question_type x kind x hazard -> line ids
_REC: dict[str, dict[str, dict[str, list[str]]]] = {
    "sowing": {
        "rabi": {"dry": ["sow_window", "rain_less", "dry_mulch", "dry_variety"],
                 "heat": ["sow_window", "heat_early", "heat_variety", "heat_irrigate"],
                 "wet": ["sow_window", "rain_more", "wet_drain", "wet_seed"],
                 "normal": ["sow_window", "rain_normal", "sow_on_time", "outlook_caveat"]},
        "kharif": {"dry": ["sow_window", "rain_less", "dry_variety", "sow_moisture"],
                   "heat": ["sow_window", "heat_warm", "heat_variety", "sow_on_time"],
                   "wet": ["sow_window", "rain_more", "wet_drain", "wet_seed"],
                   "normal": ["sow_window", "rain_normal", "sow_moisture", "outlook_caveat"]},
    },
    "water": {
        "rabi": {"dry": ["rain_less", "water_stage", "dry_mulch", "water_drip"],
                 "heat": ["heat_warm", "heat_irrigate", "water_morning", "water_drip"],
                 "wet": ["rain_more", "wet_drain", "outlook_caveat"],
                 "normal": ["rain_normal", "water_stage", "water_drip", "outlook_caveat"]},
        "kharif": {"dry": ["rain_less", "dry_mulch", "water_stage", "dry_mixed"],
                   "heat": ["heat_warm", "water_morning", "water_stage", "water_drip"],
                   "wet": ["rain_more", "wet_drain", "outlook_caveat"],
                   "normal": ["rain_normal", "water_stage", "water_drip", "outlook_caveat"]},
    },
    "insurance": {k: {"dry": ["ins_dry", "ins_enrol", "ins_docs", "ins_report"],
                      "heat": ["ins_heat", "ins_enrol", "ins_docs", "ins_report"],
                      "wet": ["ins_wet", "ins_enrol", "ins_docs", "ins_report"],
                      "normal": ["ins_enrol", "ins_docs", "ins_report", "kcc"]} for k in KINDS},
    "pest": {k: {"dry": ["pest_dry", "pest_scout", "pest_kvk"],
                 "heat": ["pest_dry", "pest_scout", "pest_kvk"],
                 "wet": ["wet_disease", "wet_drain", "pest_scout", "pest_kvk"],
                 "normal": ["pest_scout", "pest_seed", "pest_kvk"]} for k in KINDS},
    "price": {k: {h: ["price_mandi", "price_msp", "kcc"] for h in HAZARDS} for k in KINDS},
    "other": {k: {h: ["other_scope", "other_ask", "kcc"] for h in HAZARDS} for k in KINDS},
}
# (question_type, kind, hazard) -> ordered line ids; 6 x 2 x 4 = 48 keys
ADVICE: dict[tuple[str, str, str], list[str]] = {
    (q, k, h): ids for q, kinds in _REC.items() for k, hz in kinds.items() for h, ids in hz.items()}
# used to top up to 3 lines when a primary line needs data this district lacks
_BACKUP = {"sowing": ["sow_by", "sow_on_time", "sow_moisture", "outlook_caveat"],
           "water": ["water_stage", "water_drip", "outlook_caveat"],
           "insurance": ["ins_enrol", "ins_docs", "kcc"], "pest": ["pest_scout", "pest_kvk"],
           "price": ["price_mandi", "kcc"], "other": ["other_ask", "kcc"]}

PICTURE = {  # picture ids the UI knows: sow_on_time | save_water | insurance | dry_spell | heat | None
    ("sowing", "dry"): "dry_spell", ("sowing", "heat"): "heat", ("sowing", "wet"): "sow_on_time",
    ("sowing", "normal"): "sow_on_time", ("water", "dry"): "dry_spell", ("water", "heat"): "heat",
    ("water", "wet"): "save_water", ("water", "normal"): "save_water",
    ("insurance", "dry"): "insurance", ("insurance", "heat"): "insurance", ("insurance", "wet"): "insurance",
    ("insurance", "normal"): "insurance"}

# ------------------------------------------------------------------ follow-up questions (what a farmer could ask next)
QUESTION_TEXT: dict[str, dict[str, str]] = {
    "sowing": {"en": "What should I sow this time?", "hi": "इस बार क्या बोऊँ?", "mr": "यंदा काय पेरू?",
               "te": "ఈసారి ఏమి విత్తాలి?"},
    "water": {"en": "How should I irrigate?", "hi": "सिंचाई कैसे करूँ?", "mr": "पाणी कसे द्यावे?",
              "te": "నీరు ఎలా పెట్టాలి?"},
    "insurance": {"en": "How do I insure my crop?", "hi": "फसल बीमा कैसे करवाऊँ?", "mr": "पीक विमा कसा काढू?",
                  "te": "పంట బీమా ఎలా చేయించుకోవాలి?"},
    "pest": {"en": "How do I protect my crop from pests?", "hi": "कीड़ों और रोग से फसल कैसे बचाऊँ?",
             "mr": "कीड आणि रोगांपासून पीक कसे वाचवू?", "te": "పురుగులు, తెగుళ్ల నుండి పంటను ఎలా కాపాడాలి?"},
}
FOLLOWUPS = {"sowing": ("water", "insurance"), "water": ("sowing", "insurance"), "insurance": ("sowing", "pest"),
             "pest": ("water", "insurance"), "price": ("sowing", "insurance"), "other": ("sowing", "insurance")}

# ------------------------------------------------------------------ crops, months
# canonical English -> {lang: name}; keys are lower-case
CROPS: dict[str, dict[str, str]] = {
    "wheat": {"hi": "गेहूँ", "mr": "गहू", "te": "గోధుమ"},
    "gram": {"hi": "चना", "mr": "हरभरा", "te": "శనగ"},
    "rice": {"hi": "धान", "mr": "भात (धान)", "te": "వరి"},
    "maize": {"hi": "मक्का", "mr": "मका", "te": "మొక్కజొన్న"},
    "soybean": {"hi": "सोयाबीन", "mr": "सोयाबीन", "te": "సోయాబీన్"},
    "cotton": {"hi": "कपास", "mr": "कापूस", "te": "పత్తి"},
    "groundnut": {"hi": "मूँगफली", "mr": "भुईमूग", "te": "వేరుశనగ"},
    "sorghum": {"hi": "ज्वार", "mr": "ज्वारी", "te": "జొన్న"},
    "bajra": {"hi": "बाजरा", "mr": "बाजरी", "te": "సజ్జ"},
    "ragi": {"hi": "रागी", "mr": "नाचणी", "te": "రాగి"},
    "tur": {"hi": "तुअर", "mr": "तूर", "te": "కంది"},
    "moong": {"hi": "मूँग", "mr": "मूग", "te": "పెసర"},
    "urad": {"hi": "उड़द", "mr": "उडीद", "te": "మినుము"},
    "rapeseed & mustard": {"hi": "सरसों", "mr": "मोहरी", "te": "ఆవాలు"},
    "sugarcane": {"hi": "गन्ना", "mr": "ऊस", "te": "చెరకు"},
    "lentil": {"hi": "मसूर", "mr": "मसूर", "te": "మసూర్"},
    "potato": {"hi": "आलू", "mr": "बटाटा", "te": "బంగాళాదుంప"},
    "onion": {"hi": "प्याज़", "mr": "कांदा", "te": "ఉల్లి"},
    "barley": {"hi": "जौ", "mr": "जव", "te": "బార్లీ"},
    "jute": {"hi": "जूट", "mr": "ज्यूट", "te": "జనపనార"},
    "sesamum": {"hi": "तिल", "mr": "तीळ", "te": "నువ్వులు"},
    "sunflower": {"hi": "सूरजमुखी", "mr": "सूर्यफूल", "te": "పొద్దుతిరుగుడు"},
    "peas": {"hi": "मटर", "mr": "वाटाणा", "te": "బఠాణీ"},
    "other pulses": {"hi": "दलहन", "mr": "कडधान्ये", "te": "పప్పుధాన్యాలు"},
}
CROP_ALIASES = {"chickpea": "gram", "chana": "gram", "bengal gram": "gram", "paddy": "rice", "jowar": "sorghum",
                "arhar": "tur", "pigeon pea": "tur", "pigeonpea": "tur", "red gram": "tur", "mustard": "rapeseed & mustard",
                "rapeseed": "rapeseed & mustard", "rapeseed and mustard": "rapeseed & mustard", "corn": "maize",
                "mung": "moong", "green gram": "moong", "black gram": "urad", "pearl millet": "bajra",
                "finger millet": "ragi", "sesame": "sesamum", "soyabean": "soybean", "pulses": "other pulses",
                "groundnuts": "groundnut", "peanut": "groundnut", "masoor": "lentil", "gehu": "wheat"}
GENERIC_CROP = {"en": "your crop", "hi": "आपकी फसल", "mr": "तुमचे पीक", "te": "మీ పంట"}

MONTHS = {  # month number -> names
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
    "hi": ["जनवरी", "फरवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "mr": ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर",
           "नोव्हेंबर", "डिसेंबर"],
    "te": ["జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్", "జూలై", "ఆగస్టు", "సెప్టెంబర్", "అక్టోబర్",
           "నవంబర్", "డిసెంబర్"],
}
_MON_ABBR = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                              "nov", "dec"])}


def canonical_crop(name: str | None) -> str | None:
    """Lower-case canonical key for a crop name in English (or an alias / local name), else None."""
    if not name:
        return None
    n = re.sub(r"\s+", " ", str(name).strip().lower())
    if n in CROPS:
        return n
    if n in CROP_ALIASES:
        return CROP_ALIASES[n]
    for key, names in CROPS.items():
        if n in (v.lower() for v in names.values()):
            return key
    return None


def crop_label(crop: str | None, lang: str) -> str:
    if not crop:
        return GENERIC_CROP[lang]
    key = canonical_crop(crop)
    if lang == "en":
        return str(crop).strip()
    return CROPS[key][lang] if key else str(crop).strip()


def _span(a: str, b: str, lang: str) -> str:
    if a == b:
        return a
    return {"en": f"{a} to {b}", "hi": f"{a} से {b}", "mr": f"{a} ते {b}",
            "te": f"{a} నుండి {b} వరకు"}[lang]


def _day_month(m: int, day: int | None, lang: str) -> str:
    name = MONTHS[lang][m - 1]
    if day is None:
        return name
    return f"{name} {day}" if lang == "te" else f"{day} {name}"


def format_window(raw: Any, lang: str) -> str | None:
    """'2026-10-15..2026-12-15' / '2027-06..2027-07' -> localised phrase; None when it cannot be parsed."""
    if not isinstance(raw, str):
        return None
    m = re.match(r"^\s*(\d{4})-(\d{2})(?:-(\d{2}))?\s*\.\.\s*(\d{4})-(\d{2})(?:-(\d{2}))?\s*$", raw)
    if not m:
        return None
    m1, d1, m2, d2 = int(m.group(2)), m.group(3), int(m.group(5)), m.group(6)
    if not (1 <= m1 <= 12 and 1 <= m2 <= 12):
        return None
    return _span(_day_month(m1, int(d1) if d1 else None, lang), _day_month(m2, int(d2) if d2 else None, lang), lang)


def format_sow_by(raw: Any, lang: str) -> str | None:
    m = re.match(r"^\s*\d{4}-\d{2}(?:-\d{2})?\s*\.\.\s*(\d{4})-(\d{2})(?:-(\d{2}))?\s*$", raw) if isinstance(raw, str) else None
    if not m or not 1 <= int(m.group(2)) <= 12:
        return None
    return _day_month(int(m.group(2)), int(m.group(3)) if m.group(3) else None, lang)


def format_months(raw: Any, lang: str) -> str | None:
    """'Oct–Dec' / 'Jun-Sep' / 'Feb–Mar' -> 'October to December' in the language."""
    if not isinstance(raw, str):
        return None
    parts = [p.strip().lower()[:3] for p in re.split(r"[–—-]", raw) if p.strip()]
    if not parts or any(p not in _MON_ABBR for p in parts):
        return None
    a, b = _MON_ABBR[parts[0]], _MON_ABBR[parts[-1]]
    return _span(MONTHS[lang][a - 1], MONTHS[lang][b - 1], lang)


# ------------------------------------------------------------------ district data -> hazard + placeholders
def sowing_now_scenario(kpis: dict | None = None) -> str:
    """Default voice scenario: `<season whose sowing window is open now>:current` (else the default season)."""
    kpis = kpis if kpis is not None else data.get_kpis()[0]
    for s in seasons.outlook_seasons(kpis):
        if s.get("status") == "sowing_now":
            return f"{s['id']}:current"
    return f"{seasons.default_season(kpis)}:current"


def hazard_for(d: dict, scenario: str, kpis: dict | None = None) -> tuple[str, dict]:
    """Return (hazard, outlook entry) from the district's season outlook; falls back to the ENSO phase."""
    kpis = kpis if kpis is not None else data.get_kpis()[0]
    e = seasons.district_outlook(d, scenario, kpis) or {}
    rain, tmax = e.get("rain_anom_pct"), e.get("tmax_anom_c")
    kind = seasons.season_kind_of(scenario, kpis) or "kharif"
    if isinstance(rain, (int, float)) or isinstance(tmax, (int, float)):
        if isinstance(rain, (int, float)) and rain <= -10:
            return "dry", e
        if isinstance(rain, (int, float)) and rain >= 10:
            return "wet", e
        if isinstance(tmax, (int, float)) and tmax >= 0.5 and kind == "rabi":
            return "heat", e
        return "normal", e
    phase = seasons.split(scenario)[1]
    if phase == "current":
        phase = seasons.default_phase(kpis, seasons.split(scenario)[0])
    return {"elnino": "heat" if kind == "rabi" else "dry", "elnino_strong": "dry", "lanina": "wet"}.get(phase, "normal"), e


def placeholders(d: dict, scenario: str, lang: str, crop: str | None, kpis: dict | None = None) -> dict[str, str]:
    """Only values that exist in the data are returned; lines needing a missing one are skipped."""
    kpis = kpis if kpis is not None else data.get_kpis()[0]
    ctx = seasons.season_context(scenario, kpis)
    _, e = hazard_for(d, scenario, kpis)
    out: dict[str, str] = {"district": str(d.get("district") or ""), "crop": crop_label(crop, lang),
                           "kcc_phone": KCC_PHONE}
    if (w := format_window(ctx.get("sowing"), lang)):
        out["sowing_window"] = w
    if (w := format_sow_by(ctx.get("sowing"), lang)):
        out["sow_by"] = w
    if isinstance(e.get("rain_anom_pct"), (int, float)):
        out["rain_gap_pct"] = str(max(1, round(abs(e["rain_anom_pct"]))))
    if (w := format_months(e.get("rain_window"), lang)):
        out["rain_window"] = w
    if (w := format_months(e.get("heat_window"), lang)):
        out["heat_window"] = w
    if not out["district"]:
        out.pop("district")
    return out


def _needs(text: str) -> set[str]:
    return {f for _, f, _, _ in Formatter().parse(text) if f}


def default_crop(d: dict, scenario: str, kpis: dict | None = None) -> str | None:
    kind = seasons.season_kind_of(scenario, kpis if kpis is not None else data.get_kpis()[0])
    tops = personalize.district_top_crops(d, kind)
    return tops[0] if tops else None


def build_answer(d: dict, scenario: str, question_type: str, lang: str, crop: str | None = None,
                 max_lines: int = 4) -> dict:
    """{lines, picture, followups, hazard, kind, version}. Every placeholder is filled from district data."""
    lang = lang if lang in LANGS else "hi"
    qt = question_type if question_type in QUESTION_TYPES else "other"
    kpis = data.get_kpis()[0]
    kind = seasons.season_kind_of(scenario, kpis) or "kharif"
    hazard, _ = hazard_for(d, scenario, kpis)
    ph = placeholders(d, scenario, lang, crop or default_crop(d, scenario, kpis), kpis)
    lines: list[str] = []
    for lid in ADVICE[(qt, kind, hazard)] + _BACKUP[qt]:
        text = L[lid][lang]
        if _needs(text) - ph.keys():
            continue
        filled = text.format_map(ph)
        if filled not in lines:
            lines.append(filled)
        if len(lines) >= max_lines:
            break
    return {"lines": lines, "picture": PICTURE.get((qt, hazard)), "hazard": hazard, "kind": kind,
            "followups": [QUESTION_TEXT[x][lang] for x in FOLLOWUPS[qt]], "version": ADVICE_VERSION}


# ------------------------------------------------------------------ fixed voice phrases
CONFIRM = {  # question_type -> lang -> template ({district}, {crop})
    "sowing": {"en": "You are asking about sowing {crop} in {district}, right?",
               "hi": "{district} में {crop} बोने की बात है, सही?",
               "mr": "{district} मध्ये {crop} पेरणीबद्दल विचारत आहात, बरोबर?",
               "te": "{district}లో {crop} విత్తడం గురించి అడుగుతున్నారు, సరేనా?"},
    "water": {"en": "You are asking about water for {crop} in {district}, right?",
              "hi": "{district}, {crop}: पानी की बात है, सही?",
              "mr": "{district}, {crop}: पाण्याबद्दल विचारत आहात, बरोबर?",
              "te": "{district}లో {crop} కోసం నీటి గురించి అడుగుతున్నారు, సరేనా?"},
    "insurance": {"en": "You are asking about crop insurance for {crop} in {district}, right?",
                  "hi": "{district}, {crop}: फसल बीमा की बात है, सही?",
                  "mr": "{district}, {crop}: पीक विम्याबद्दल विचारत आहात, बरोबर?",
                  "te": "{district}లో {crop} పంట బీమా గురించి అడుగుతున్నారు, సరేనా?"},
    "pest": {"en": "You are asking about pests and disease in {crop} in {district}, right?",
             "hi": "{district}, {crop}: कीड़ों और रोग की बात है, सही?",
             "mr": "{district}, {crop}: कीड व रोगाबद्दल विचारत आहात, बरोबर?",
             "te": "{district}లో {crop} పురుగులు, తెగుళ్ల గురించి అడుగుతున్నారు, సరేనా?"},
    "price": {"en": "You are asking about the price of {crop} in {district}, right?",
              "hi": "{district}, {crop}: भाव की बात है, सही?",
              "mr": "{district}, {crop}: भावाबद्दल विचारत आहात, बरोबर?",
              "te": "{district}లో {crop} ధర గురించి అడుగుతున్నారు, సరేనా?"},
    "other": {"en": "You are asking about farming in {district}, right?",
              "hi": "{district} में खेती के बारे में पूछ रहे हैं, सही?",
              "mr": "{district} मधील शेतीबद्दल विचारत आहात, बरोबर?",
              "te": "{district}లో వ్యవసాయం గురించి అడుగుతున్నారు, సరేనా?"},
}
MISSED = {"en": "Sorry, I did not catch that. Please say it again.",
          "hi": "माफ़ कीजिए, ठीक से सुनाई नहीं दिया। फिर से बोलिए।",
          "mr": "माफ करा, नीट ऐकू आले नाही. कृपया पुन्हा सांगा.",
          "te": "క్షమించండి, సరిగా వినబడలేదు. దయచేసి మళ్లీ చెప్పండి."}
HANDOFF = {"en": "Hold the phone near your mouth and try again, or talk to the Kisan Call Centre. The call is free.",
           "hi": "फ़ोन मुँह के पास रखकर फिर बोलिए, या किसान कॉल सेंटर से बात कीजिए। कॉल मुफ़्त है।",
           "mr": "फोन तोंडाजवळ धरून पुन्हा बोला, किंवा किसान कॉल सेंटरशी बोला. कॉल मोफत आहे.",
           "te": "ఫోన్‌ను నోటి దగ్గర పెట్టి మళ్లీ చెప్పండి, లేదా కిసాన్ కాల్ సెంటర్‌తో మాట్లాడండి. కాల్ ఉచితం."}
HANDOFF_INFO = {"label": KCC_LABEL, "phone": KCC_PHONE}

# ---- distress support (voice agent tool `offer_support`). National, free helplines; no district directory in our data.
TELEMANAS_PHONE = "14416"
EMERGENCY_PHONE = "112"
SUPPORT_CONTACTS = [
    {"id": "kcc", "label": "Kisan Call Centre: help with crop loss, relief and your district agriculture office",
     "phone": KCC_PHONE},
    {"id": "telemanas", "label": "Tele-MANAS: free support any time if you feel low or hopeless", "phone": TELEMANAS_PHONE},
    {"id": "emergency", "label": "Emergency (if someone is in danger now)", "phone": EMERGENCY_PHONE},
]
SUPPORT_SAY = {
    "en": "I am sorry this season is so hard. You are not alone. The Kisan Call Centre on 1800-180-1551 can put you in "
          "touch with the district agriculture office about losses and relief. If you feel low or hopeless, Tele-MANAS "
          "on 14416 will listen, any time. Both calls are free.",
    "hi": "मुझे दुख है कि यह मौसम इतना कठिन है। आप अकेले नहीं हैं। किसान कॉल सेंटर 1800-180-1551 नुकसान और राहत के लिए "
          "आपकी बात ज़िला कृषि कार्यालय तक पहुँचा सकता है। मन बहुत भारी या निराश लगे तो टेली-मानस 14416 पर कभी भी बात "
          "कीजिए। दोनों कॉल मुफ़्त हैं।",
    "mr": "हा हंगाम इतका कठीण आहे याचे मला वाईट वाटते. तुम्ही एकटे नाही. किसान कॉल सेंटर 1800-180-1551 नुकसान आणि "
          "मदतीसाठी तुमचे म्हणणे जिल्हा कृषी कार्यालयापर्यंत पोहोचवू शकते. मन खूप उदास किंवा निराश वाटले तर टेली-मानस "
          "14416 वर कधीही बोला. दोन्ही कॉल मोफत आहेत.",
    "te": "ఈ సీజన్ ఇంత కష్టంగా ఉన్నందుకు బాధగా ఉంది. మీరు ఒంటరి కాదు. నష్టం, సహాయం కోసం కిసాన్ కాల్ సెంటర్ 1800-180-1551 "
          "మిమ్మల్ని జిల్లా వ్యవసాయ కార్యాలయంతో కలుపుతుంది. మనసు బాగాలేకపోయినా, నిరాశగా ఉన్నా టెలి-మానస్ 14416కి "
          "ఎప్పుడైనా ఫోన్ చేయండి. రెండు కాల్స్ ఉచితం.",
}


def confirm_prompt(d: dict, question_type: str, lang: str, crop: str | None, scenario: str) -> str:
    lang = lang if lang in LANGS else "hi"
    qt = question_type if question_type in CONFIRM else "other"
    c = crop_label(crop or default_crop(d, scenario), lang)
    return CONFIRM[qt][lang].format(district=d.get("district") or "", crop=c)
