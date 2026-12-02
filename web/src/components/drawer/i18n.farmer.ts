// Farmer-view strings added Dec 2026 (season switch, Ask button, schemes, "Past years", helpline).
// These win over i18n.ts for the same key. Machine-drafted; not yet reviewed by native speakers.
// bn/ta/kn/gu/or carry only the short labels; longer text falls back to English.
import type { Lang } from '../../types'

type Dict = Record<string, string>

const en: Dict = {
  'form.crops': 'Crops you grow', 'form.crops.hint': 'Pick all that you grow (1 to {n})', 'form.crops.max': 'You can pick up to {n} crops. Tap a crop again to remove it.',
  'form.water': 'Water / irrigation source',
  'tab.trends': 'Past years',
  'season.pick': 'Season',
  'ask.fab': 'Ask a question', 'ask.input': 'Type your question…', 'ask.label': 'Your question', 'ask.answer': 'Your answer',
  'ask.note': 'Answers use your district’s data', 'ask.thinking': 'Thinking…', 'ask.send': 'Send',
  'ask.s1': 'What should I sow this season?', 'ask.s2': 'Should I buy crop insurance?', 'ask.s3': 'When should I sow?',
  'help.mind': 'Feeling low or hopeless? Tele-MANAS 14416', 'help.mind.d': 'Free, any time, in your language',
  'schemes.title': 'Government schemes you can use', 'schemes.where': 'Where to apply',
  'scheme.pmfby': 'Crop insurance (PMFBY)', 'scheme.pmfby.d': 'Pays you if drought, flood, pests or disease damage your crop.',
  'scheme.pmfby.w': 'Your bank (if you have a crop loan), a Common Service Centre (CSC), or pmfby.gov.in. Helpline 14447. Enrol before the season’s last date.',
  'scheme.pmksy': 'Irrigation help (PMKSY)', 'scheme.pmksy.d': 'Support for drip and sprinkler sets, farm ponds and water-saving works.',
  'scheme.pmksy.w': 'District agriculture or horticulture office, or your block agriculture office.',
  'scheme.nfsm': 'Better seed and training (NFSM)', 'scheme.nfsm.d': 'Good seed, field demonstrations and farm tools for rice, wheat, pulses and millets.',
  'scheme.nfsm.w': 'Block agriculture office or Krishi Vigyan Kendra (KVK). Ask what is on offer in your district this season.',
  'scheme.pmddky': 'PM Dhan-Dhaanya Krishi Yojana', 'scheme.pmddky.d': 'Extra help for 100 districts with low farm yields: seed, irrigation, storage and loans together.',
  'scheme.pmddky.w': 'Only in selected districts. Ask your district agriculture office if your district is included.',
  'past.title': 'The last {n} years in {district}',
  'past.bad': '{b} of the last {n} years had a smaller harvest.', 'past.none': 'No year with a smaller harvest in the last {n} years.',
  'past.badrain': 'In {k} of those years, there was less rain than normal.',
  'past.good': 'Good harvest', 'past.normal': 'Normal harvest', 'past.badh': 'Smaller harvest',
  'past.rmore': 'More rain', 'past.rnorm': 'Normal rain', 'past.rless': 'Less rain', 'past.rnone': 'No rain data',
  'past.charts': 'See the full charts',
}

const hi: Dict = {
  'form.crops': 'आप कौन सी फसलें उगाते हैं', 'form.crops.hint': 'जितनी उगाते हैं सब चुनें (1 से {n})', 'form.crops.max': 'आप अधिकतम {n} फसलें चुन सकते हैं। हटाने के लिए फसल पर फिर दबाएँ।',
  'form.water': 'पानी / सिंचाई का स्रोत', 'tab.trends': 'पिछले साल', 'season.pick': 'मौसम',
  'ask.fab': 'सवाल पूछें', 'ask.input': 'अपना सवाल लिखें…', 'ask.label': 'आपका सवाल', 'ask.answer': 'आपका जवाब',
  'ask.note': 'जवाब आपके ज़िले के आँकड़ों से', 'ask.thinking': 'सोच रहा है…', 'ask.send': 'भेजें',
  'ask.s1': 'इस मौसम में क्या बोऊँ?', 'ask.s2': 'क्या फसल बीमा लेना चाहिए?', 'ask.s3': 'बुवाई कब करूँ?',
  'help.mind': 'मन भारी या निराश? टेली-मानस 14416', 'help.mind.d': 'मुफ़्त, कभी भी, आपकी भाषा में',
  'schemes.title': 'आपके काम की सरकारी योजनाएँ', 'schemes.where': 'कहाँ आवेदन करें',
  'scheme.pmfby': 'फसल बीमा (PMFBY)', 'scheme.pmfby.d': 'सूखा, बाढ़, कीट या बीमारी से फसल खराब हो तो पैसा मिलता है।',
  'scheme.pmfby.w': 'आपका बैंक (अगर फसल ऋण है), जन सेवा केंद्र (CSC), या pmfby.gov.in. हेल्पलाइन 14447. मौसम की अंतिम तारीख से पहले नामांकन करें।',
  'scheme.pmksy': 'सिंचाई में मदद (PMKSY)', 'scheme.pmksy.d': 'ड्रिप और स्प्रिंकलर, खेत तालाब और पानी बचाने के कामों में मदद।',
  'scheme.pmksy.w': 'ज़िला कृषि या उद्यान कार्यालय, या ब्लॉक कृषि कार्यालय।',
  'scheme.nfsm': 'अच्छे बीज और प्रशिक्षण (NFSM)', 'scheme.nfsm.d': 'धान, गेहूँ, दालों और मोटे अनाज के लिए अच्छे बीज, खेत पर प्रदर्शन और औज़ार।',
  'scheme.nfsm.w': 'ब्लॉक कृषि कार्यालय या कृषि विज्ञान केंद्र (KVK)। पूछें कि इस मौसम आपके ज़िले में क्या मिल रहा है।',
  'scheme.pmddky': 'पीएम धन-धान्य कृषि योजना', 'scheme.pmddky.d': 'कम पैदावार वाले 100 ज़िलों के लिए अतिरिक्त मदद: बीज, सिंचाई, भंडारण और ऋण एक साथ।',
  'scheme.pmddky.w': 'सिर्फ़ चुने हुए ज़िलों में। ज़िला कृषि कार्यालय से पूछें कि आपका ज़िला शामिल है या नहीं।',
  'past.title': '{district} में पिछले {n} साल',
  'past.bad': 'पिछले {n} में से {b} साल फसल कम रही।', 'past.none': 'पिछले {n} साल में फसल कम नहीं रही।',
  'past.badrain': 'उन सालों में से {k} में बारिश सामान्य से कम थी।',
  'past.good': 'अच्छी फसल', 'past.normal': 'सामान्य फसल', 'past.badh': 'कम फसल',
  'past.rmore': 'ज़्यादा बारिश', 'past.rnorm': 'सामान्य बारिश', 'past.rless': 'कम बारिश', 'past.rnone': 'बारिश का आँकड़ा नहीं',
  'past.charts': 'पूरे चार्ट देखें',
}

const mr: Dict = {
  'form.crops': 'तुम्ही कोणती पिके घेता', 'form.crops.hint': 'घेत असलेली सर्व निवडा (1 ते {n})', 'form.crops.max': 'तुम्ही जास्तीत जास्त {n} पिके निवडू शकता. काढण्यासाठी पिकावर पुन्हा दाबा.',
  'form.water': 'पाणी / सिंचनाचा स्रोत', 'tab.trends': 'मागील वर्षे', 'season.pick': 'हंगाम',
  'ask.fab': 'प्रश्न विचारा', 'ask.input': 'तुमचा प्रश्न लिहा…', 'ask.label': 'तुमचा प्रश्न', 'ask.answer': 'तुमचे उत्तर',
  'ask.note': 'उत्तरे तुमच्या जिल्ह्याच्या माहितीवरून', 'ask.thinking': 'विचार करत आहे…', 'ask.send': 'पाठवा',
  'ask.s1': 'या हंगामात काय पेरू?', 'ask.s2': 'पीक विमा घ्यावा का?', 'ask.s3': 'पेरणी कधी करू?',
  'help.mind': 'मन उदास किंवा निराश? टेली-मानस 14416', 'help.mind.d': 'मोफत, कधीही, तुमच्या भाषेत',
  'schemes.title': 'तुमच्या उपयोगाच्या सरकारी योजना', 'schemes.where': 'कुठे अर्ज करायचा',
  'scheme.pmfby': 'पीक विमा (PMFBY)', 'scheme.pmfby.d': 'दुष्काळ, पूर, कीड किंवा रोगाने पीक खराब झाले तर पैसे मिळतात.',
  'scheme.pmfby.w': 'तुमची बँक (पीक कर्ज असल्यास), CSC केंद्र, किंवा pmfby.gov.in. हेल्पलाइन 14447. हंगामाच्या शेवटच्या तारखेआधी नोंदणी करा.',
  'scheme.pmksy': 'सिंचनासाठी मदत (PMKSY)', 'scheme.pmksy.d': 'ठिबक आणि तुषार संच, शेततळे आणि पाणी वाचवण्याच्या कामांसाठी मदत.',
  'scheme.pmksy.w': 'जिल्हा कृषी किंवा फलोत्पादन कार्यालय, किंवा तालुका कृषी कार्यालय.',
  'scheme.nfsm': 'चांगले बियाणे आणि प्रशिक्षण (NFSM)', 'scheme.nfsm.d': 'भात, गहू, कडधान्ये आणि भरडधान्यांसाठी चांगले बियाणे, प्रात्यक्षिके आणि अवजारे.',
  'scheme.nfsm.w': 'तालुका कृषी कार्यालय किंवा कृषी विज्ञान केंद्र (KVK). या हंगामात तुमच्या जिल्ह्यात काय मिळते ते विचारा.',
  'scheme.pmddky': 'पीएम धन-धान्य कृषी योजना', 'scheme.pmddky.d': 'कमी उत्पादनाच्या 100 जिल्ह्यांसाठी जास्तीची मदत: बियाणे, सिंचन, साठवण आणि कर्ज एकत्र.',
  'scheme.pmddky.w': 'फक्त निवडक जिल्ह्यांत. तुमचा जिल्हा समाविष्ट आहे का ते जिल्हा कृषी कार्यालयात विचारा.',
  'past.title': '{district} मधील मागील {n} वर्षे',
  'past.bad': 'मागील {n} पैकी {b} वर्षी पीक कमी आले.', 'past.none': 'मागील {n} वर्षांत पीक कमी आले नाही.',
  'past.badrain': 'त्या वर्षांपैकी {k} वर्षी पाऊस सामान्यपेक्षा कमी होता.',
  'past.good': 'चांगले पीक', 'past.normal': 'साधारण पीक', 'past.badh': 'कमी पीक',
  'past.rmore': 'जास्त पाऊस', 'past.rnorm': 'साधारण पाऊस', 'past.rless': 'कमी पाऊस', 'past.rnone': 'पावसाची माहिती नाही',
  'past.charts': 'पूर्ण तक्ते पाहा',
}

const te: Dict = {
  'form.crops': 'మీరు పండించే పంటలు', 'form.crops.hint': 'మీరు పండించేవన్నీ ఎంచుకోండి (1 నుండి {n})', 'form.crops.max': 'మీరు గరిష్టంగా {n} పంటలు ఎంచుకోవచ్చు. తీసివేయడానికి పంటను మళ్ళీ నొక్కండి.',
  'form.water': 'నీరు / సాగునీటి వనరు', 'tab.trends': 'గత సంవత్సరాలు', 'season.pick': 'సీజన్',
  'ask.fab': 'ప్రశ్న అడగండి', 'ask.input': 'మీ ప్రశ్న రాయండి…', 'ask.label': 'మీ ప్రశ్న', 'ask.answer': 'మీ జవాబు',
  'ask.note': 'జవాబులు మీ జిల్లా సమాచారం నుంచి', 'ask.thinking': 'ఆలోచిస్తోంది…', 'ask.send': 'పంపండి',
  'ask.s1': 'ఈ సీజన్‌లో ఏమి విత్తాలి?', 'ask.s2': 'పంట బీమా తీసుకోవాలా?', 'ask.s3': 'ఎప్పుడు విత్తాలి?',
  'help.mind': 'మనసు బాగాలేదా? టెలి-మానస్ 14416', 'help.mind.d': 'ఉచితం, ఎప్పుడైనా, మీ భాషలో',
  'schemes.title': 'మీకు ఉపయోగపడే ప్రభుత్వ పథకాలు', 'schemes.where': 'ఎక్కడ దరఖాస్తు చేయాలి',
  'scheme.pmfby': 'పంట బీమా (PMFBY)', 'scheme.pmfby.d': 'కరువు, వరద, చీడపీడలు లేదా తెగుళ్లతో పంట నష్టపోతే డబ్బు వస్తుంది.',
  'scheme.pmfby.w': 'మీ బ్యాంకు (పంట రుణం ఉంటే), కామన్ సర్వీస్ సెంటర్ (CSC), లేదా pmfby.gov.in. హెల్ప్‌లైన్ 14447. సీజన్ చివరి తేదీ లోపు నమోదు చేసుకోండి.',
  'scheme.pmksy': 'సాగునీటి సహాయం (PMKSY)', 'scheme.pmksy.d': 'డ్రిప్, స్ప్రింక్లర్, పంట కుంటలు, నీటి ఆదా పనులకు సహాయం.',
  'scheme.pmksy.w': 'జిల్లా వ్యవసాయ లేదా ఉద్యాన కార్యాలయం, లేదా మండల వ్యవసాయ అధికారి.',
  'scheme.nfsm': 'మంచి విత్తనాలు, శిక్షణ (NFSM)', 'scheme.nfsm.d': 'వరి, గోధుమ, పప్పుధాన్యాలు, చిరుధాన్యాలకు నాణ్యమైన విత్తనాలు, ప్రదర్శనలు, పనిముట్లు.',
  'scheme.nfsm.w': 'మండల వ్యవసాయ కార్యాలయం లేదా కృషి విజ్ఞాన కేంద్రం (KVK). ఈ సీజన్‌లో మీ జిల్లాలో ఏమి ఉందో అడగండి.',
  'scheme.pmddky': 'పీఎం ధన్-ధాన్య కృషి యోజన', 'scheme.pmddky.d': 'తక్కువ దిగుబడి ఉన్న 100 జిల్లాలకు అదనపు సహాయం: విత్తనాలు, సాగునీరు, నిల్వ, రుణం కలిపి.',
  'scheme.pmddky.w': 'ఎంపిక చేసిన జిల్లాల్లో మాత్రమే. మీ జిల్లా ఉందో లేదో జిల్లా వ్యవసాయ కార్యాలయంలో అడగండి.',
  'past.title': '{district}లో గత {n} సంవత్సరాలు',
  'past.bad': 'గత {n} సంవత్సరాల్లో {b} సంవత్సరాలు పంట తక్కువగా పండింది.', 'past.none': 'గత {n} సంవత్సరాల్లో పంట తక్కువగా పండిన సంవత్సరం లేదు.',
  'past.badrain': 'ఆ సంవత్సరాల్లో {k}లో వర్షం సాధారణం కంటే తక్కువ.',
  'past.good': 'మంచి పంట', 'past.normal': 'సాధారణ పంట', 'past.badh': 'తక్కువ పంట',
  'past.rmore': 'ఎక్కువ వర్షం', 'past.rnorm': 'సాధారణ వర్షం', 'past.rless': 'తక్కువ వర్షం', 'past.rnone': 'వర్షం సమాచారం లేదు',
  'past.charts': 'పూర్తి చార్టులు చూడండి',
}

// short labels only
const bn: Dict = { 'form.water': 'জল / সেচের উৎস', 'tab.trends': 'আগের বছরগুলো', 'season.pick': 'মরসুম', 'ask.fab': 'প্রশ্ন করুন', 'ask.input': 'আপনার প্রশ্ন লিখুন…', 'ask.label': 'আপনার প্রশ্ন', 'help.mind': 'মন খারাপ বা হতাশ? টেলি-মানস 14416', 'help.mind.d': 'বিনামূল্যে, যেকোনো সময়, আপনার ভাষায়', 'form.crops': 'আপনি কোন ফসল চাষ করেন', 'form.crops.hint': 'যা যা চাষ করেন সব বেছে নিন (১ থেকে {n})', 'form.crops.max': 'সর্বোচ্চ {n}টি ফসল বাছতে পারবেন। বাদ দিতে ফসলটিতে আবার চাপুন।' }
const ta: Dict = { 'form.water': 'நீர் / பாசன ஆதாரம்', 'tab.trends': 'கடந்த ஆண்டுகள்', 'season.pick': 'பருவம்', 'ask.fab': 'கேள்வி கேளுங்கள்', 'ask.input': 'உங்கள் கேள்வியை எழுதுங்கள்…', 'ask.label': 'உங்கள் கேள்வி', 'help.mind': 'மனம் சோர்வா? டெலி-மானஸ் 14416', 'help.mind.d': 'இலவசம், எப்போதும், உங்கள் மொழியில்', 'form.crops': 'நீங்கள் பயிரிடும் பயிர்கள்', 'form.crops.hint': 'பயிரிடுவதை எல்லாம் தேர்ந்தெடுங்கள் (1 முதல் {n})', 'form.crops.max': 'அதிகபட்சம் {n} பயிர்கள் தேர்ந்தெடுக்கலாம். நீக்க பயிரை மீண்டும் தொடுங்கள்.' }
const kn: Dict = { 'form.water': 'ನೀರು / ನೀರಾವರಿ ಮೂಲ', 'tab.trends': 'ಹಿಂದಿನ ವರ್ಷಗಳು', 'season.pick': 'ಹಂಗಾಮು', 'ask.fab': 'ಪ್ರಶ್ನೆ ಕೇಳಿ', 'ask.input': 'ನಿಮ್ಮ ಪ್ರಶ್ನೆ ಬರೆಯಿರಿ…', 'ask.label': 'ನಿಮ್ಮ ಪ್ರಶ್ನೆ', 'help.mind': 'ಮನಸ್ಸು ಭಾರವೇ? ಟೆಲಿ-ಮಾನಸ್ 14416', 'help.mind.d': 'ಉಚಿತ, ಯಾವಾಗ ಬೇಕಾದರೂ, ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ', 'form.crops': 'ನೀವು ಬೆಳೆಯುವ ಬೆಳೆಗಳು', 'form.crops.hint': 'ನೀವು ಬೆಳೆಯುವ ಎಲ್ಲವನ್ನೂ ಆರಿಸಿ (1 ರಿಂದ {n})', 'form.crops.max': 'ಗರಿಷ್ಠ {n} ಬೆಳೆಗಳನ್ನು ಆರಿಸಬಹುದು. ತೆಗೆಯಲು ಬೆಳೆಯನ್ನು ಮತ್ತೆ ಒತ್ತಿ.' }
const gu: Dict = { 'form.water': 'પાણી / સિંચાઈનો સ્ત્રોત', 'tab.trends': 'પાછલાં વર્ષો', 'season.pick': 'ઋતુ', 'ask.fab': 'પ્રશ્ન પૂછો', 'ask.input': 'તમારો પ્રશ્ન લખો…', 'ask.label': 'તમારો પ્રશ્ન', 'help.mind': 'મન ઉદાસ કે નિરાશ? ટેલી-માનસ 14416', 'help.mind.d': 'મફત, ગમે ત્યારે, તમારી ભાષામાં', 'form.crops': 'તમે ઉગાડો છો તે પાકો', 'form.crops.hint': 'જે ઉગાડો છો તે બધા પસંદ કરો (1 થી {n})', 'form.crops.max': 'વધુમાં વધુ {n} પાક પસંદ કરી શકો. કાઢવા માટે પાક ફરી દબાવો.' }
const or: Dict = { 'form.water': 'ପାଣି / ଜଳସେଚନ ଉତ୍ସ', 'tab.trends': 'ଗତ ବର୍ଷଗୁଡ଼ିକ', 'season.pick': 'ଋତୁ', 'ask.fab': 'ପ୍ରଶ୍ନ ପଚାରନ୍ତୁ', 'ask.input': 'ଆପଣଙ୍କ ପ୍ରଶ୍ନ ଲେଖନ୍ତୁ…', 'ask.label': 'ଆପଣଙ୍କ ପ୍ରଶ୍ନ', 'help.mind': 'ମନ ଦୁଃଖୀ ବା ନିରାଶ? ଟେଲି-ମାନସ 14416', 'help.mind.d': 'ମାଗଣା, ଯେକୌଣସି ସମୟରେ, ଆପଣଙ୍କ ଭାଷାରେ', 'form.crops': 'ଆପଣ ଚାଷ କରୁଥିବା ଫସଲ', 'form.crops.hint': 'ଯାହା ଚାଷ କରନ୍ତି ସବୁ ବାଛନ୍ତୁ (1 ରୁ {n})', 'form.crops.max': 'ସର୍ବାଧିକ {n} ଫସଲ ବାଛିପାରିବେ। ହଟାଇବାକୁ ଫସଲକୁ ପୁଣି ଦବାନ୍ତୁ।' }

export const FARMER: Partial<Record<Lang, Dict>> = { en, hi, mr, te, bn, ta, kn, gu, or }
