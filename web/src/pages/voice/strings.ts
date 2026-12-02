import type { VoiceLang } from '../../lib/voice'

export const LANGS: { id: VoiceLang; label: string; bcp: string }[] = [
  { id: 'hi', label: 'हिन्दी', bcp: 'hi-IN' },
  { id: 'mr', label: 'मराठी', bcp: 'mr-IN' },
  { id: 'te', label: 'తెలుగు', bcp: 'te-IN' },
  { id: 'en', label: 'English', bcp: 'en-IN' },
]

export interface Strings {
  title: string; intro: string; greeting: string; listening: string; releaseToSend: string; cancel: string
  youAsked: string; yes: string; noAgain: string; orSayYes: string
  thinking: string; stillThinking: string; stop: string
  replay: string; slower: string; share: string; next: string
  more: string; person: string; callCentre: string
  missed: string; missedHelp: string; sayAgain: string
  tapToTalk: string; release: string; stopListening: string; wait: string; speakingStop: string
  typeInstead: string; typeLabel: string; send: string; typePlaceholder: string
  micDenied: string; micUnsupported: string; netError: string; retry: string
  pickDistrict: string; language: string; examples: string[]; scenarios: string; copied: string; shareHead: string
  pictures: Record<string, string>
}

// All copy below needs native-speaker review. // needs native-speaker review
export const STR: Record<VoiceLang, Strings> = {
  hi: {
    title: 'बोलकर पूछिए', intro: 'नीचे का बटन दबाकर रखिए और बोलिए। या इनमें से कोई सवाल छूकर पूछिए:',
    greeting: 'नमस्ते। बटन दबाकर बोलिए, मैं आपके ज़िले के लिए बताऊँगा।',
    listening: 'सुन रहे हैं…', releaseToSend: 'बोलकर बटन छोड़ दीजिए', cancel: 'रद्द करें',
    youAsked: 'आपने पूछा', yes: 'हाँ', noAgain: 'नहीं, फिर से', orSayYes: 'या बोलकर जवाब दें',
    thinking: 'ठीक है, देख रहे हैं…', stillThinking: 'थोड़ा और समय लग रहा है…', stop: 'रोकें',
    replay: 'फिर सुनें', slower: 'धीरे बोलें', share: 'भेजें', next: 'आगे',
    more: 'और कुछ पूछना है?', person: 'किसी व्यक्ति से बात करें', callCentre: 'किसान कॉल सेंटर',
    missed: 'माफ़ कीजिए, ठीक से सुनाई नहीं दिया।', missedHelp: 'फ़ोन मुँह के पास रखकर फिर बोलिए, या किसान कॉल सेंटर से बात कीजिए। कॉल मुफ़्त है।', sayAgain: 'फिर से बोलिए',
    tapToTalk: 'दबाकर बोलिए', release: 'छोड़ें, भेज दें', stopListening: 'छोड़ें, भेज दें', wait: 'रुकिए…', speakingStop: 'रोकें',
    typeInstead: 'लिखकर पूछें', typeLabel: 'अपना सवाल लिखिए', send: 'भेजें', typePlaceholder: 'जैसे: इस बार क्या बोऊँ?',
    micDenied: 'माइक की अनुमति बंद है। फ़ोन की सेटिंग में माइक चालू कीजिए, या नीचे लिखकर पूछिए।', micUnsupported: 'यह फ़ोन आवाज़ रिकॉर्ड नहीं कर सकता। लिखकर पूछिए।',
    netError: 'जवाब नहीं मिला। नेटवर्क देखकर फिर कोशिश कीजिए। आपका सवाल सुरक्षित है।', retry: 'फिर कोशिश करें',
    pickDistrict: 'अपना ज़िला चुनिए', language: 'भाषा',
    examples: ['इस बार क्या बोऊँ?', 'फसल बीमा कैसे करवाऊँ?', 'बारिश कैसी रहेगी?'],
    scenarios: 'पिछले सालों के आधार पर परिदृश्य, सटीक पूर्वानुमान नहीं।', copied: 'नक़ल हो गया', shareHead: 'अन्नदृष्टि',
    pictures: { sow_on_time: 'समय पर बोइए', save_water: 'पानी बचाइए', insurance: 'फसल बीमा', dry_spell: 'बारिश कम रह सकती है', heat: 'गर्मी ज़्यादा पड़ सकती है' },
  },
  mr: {
    title: 'बोलून विचारा', intro: 'खालचे बटण दाबून ठेवा आणि बोला. किंवा यापैकी एखादा प्रश्न दाबा:',
    greeting: 'नमस्कार. बटण दाबून बोला, मी तुमच्या जिल्ह्यासाठी सांगेन.',
    listening: 'ऐकत आहोत…', releaseToSend: 'बोलून झाल्यावर बटण सोडा', cancel: 'रद्द करा',
    youAsked: 'तुम्ही विचारले', yes: 'होय', noAgain: 'नाही, पुन्हा', orSayYes: 'किंवा बोलून उत्तर द्या',
    thinking: 'ठीक आहे, पाहतो आहे…', stillThinking: 'थोडा जास्त वेळ लागतो आहे…', stop: 'थांबवा',
    replay: 'पुन्हा ऐका', slower: 'हळू बोला', share: 'पाठवा', next: 'पुढे',
    more: 'आणखी काही विचारायचे आहे?', person: 'कोणाशी तरी बोला', callCentre: 'किसान कॉल सेंटर',
    missed: 'माफ करा, नीट ऐकू आले नाही.', missedHelp: 'फोन तोंडाजवळ धरून पुन्हा बोला, किंवा किसान कॉल सेंटरशी बोला. कॉल मोफत आहे.', sayAgain: 'पुन्हा बोला',
    tapToTalk: 'दाबून बोला', release: 'सोडा, पाठवा', stopListening: 'सोडा, पाठवा', wait: 'थांबा…', speakingStop: 'थांबवा',
    typeInstead: 'लिहून विचारा', typeLabel: 'तुमचा प्रश्न लिहा', send: 'पाठवा', typePlaceholder: 'उदा. यंदा काय पेरू?',
    micDenied: 'मायक्रोफोनची परवानगी बंद आहे. फोनच्या सेटिंगमध्ये चालू करा, किंवा खाली लिहून विचारा.', micUnsupported: 'हा फोन आवाज रेकॉर्ड करू शकत नाही. लिहून विचारा.',
    netError: 'उत्तर मिळाले नाही. नेटवर्क तपासून पुन्हा प्रयत्न करा. तुमचा प्रश्न जपून ठेवला आहे.', retry: 'पुन्हा प्रयत्न करा',
    pickDistrict: 'तुमचा जिल्हा निवडा', language: 'भाषा',
    examples: ['यंदा काय पेरू?', 'पीक विमा कसा काढू?', 'पाऊस कसा राहील?'],
    scenarios: 'मागील वर्षांवर आधारित परिस्थिती, अचूक अंदाज नाही.', copied: 'कॉपी झाले', shareHead: 'अन्नदृष्टी',
    pictures: { sow_on_time: 'वेळेवर पेरा', save_water: 'पाणी वाचवा', insurance: 'पीक विमा', dry_spell: 'पाऊस कमी राहू शकतो', heat: 'उष्णता जास्त राहू शकते' },
  },
  te: {
    title: 'మాట్లాడి అడగండి', intro: 'కింది బటన్ నొక్కి పట్టుకుని మాట్లాడండి. లేదా ఈ ప్రశ్నలలో ఒకదాన్ని నొక్కండి:',
    greeting: 'నమస్కారం. బటన్ నొక్కి మాట్లాడండి, మీ జిల్లా కోసం చెబుతాను.',
    listening: 'వింటున్నాం…', releaseToSend: 'మాట్లాడాక బటన్ వదలండి', cancel: 'రద్దు',
    youAsked: 'మీరు అడిగారు', yes: 'అవును', noAgain: 'కాదు, మళ్లీ', orSayYes: 'లేదా మాట్లాడి చెప్పండి',
    thinking: 'సరే, చూస్తున్నాను…', stillThinking: 'కొంచెం ఎక్కువ సమయం పడుతోంది…', stop: 'ఆపండి',
    replay: 'మళ్లీ వినండి', slower: 'నెమ్మదిగా', share: 'పంపండి', next: 'తర్వాత',
    more: 'ఇంకేమైనా అడగాలా?', person: 'ఒకరితో మాట్లాడండి', callCentre: 'కిసాన్ కాల్ సెంటర్',
    missed: 'క్షమించండి, సరిగ్గా వినపడలేదు.', missedHelp: 'ఫోన్ నోటి దగ్గర పెట్టి మళ్లీ మాట్లాడండి, లేదా కిసాన్ కాల్ సెంటర్‌తో మాట్లాడండి. కాల్ ఉచితం.', sayAgain: 'మళ్లీ చెప్పండి',
    tapToTalk: 'నొక్కి మాట్లాడండి', release: 'వదలండి, పంపండి', stopListening: 'వదలండి, పంపండి', wait: 'ఆగండి…', speakingStop: 'ఆపండి',
    typeInstead: 'టైప్ చేసి అడగండి', typeLabel: 'మీ ప్రశ్న రాయండి', send: 'పంపండి', typePlaceholder: 'ఉదా: ఈసారి ఏం విత్తాలి?',
    micDenied: 'మైక్ అనుమతి ఆఫ్‌లో ఉంది. ఫోన్ సెట్టింగ్స్‌లో ఆన్ చేయండి, లేదా కింద టైప్ చేయండి.', micUnsupported: 'ఈ ఫోన్ ఆడియో రికార్డ్ చేయలేదు. టైప్ చేసి అడగండి.',
    netError: 'జవాబు రాలేదు. నెట్‌వర్క్ చూసి మళ్లీ ప్రయత్నించండి. మీ ప్రశ్న భద్రంగా ఉంది.', retry: 'మళ్లీ ప్రయత్నించండి',
    pickDistrict: 'మీ జిల్లాను ఎంచుకోండి', language: 'భాష',
    examples: ['ఈసారి ఏం విత్తాలి?', 'పంట బీమా ఎలా చేయించాలి?', 'వర్షం ఎలా ఉంటుంది?'],
    scenarios: 'గత సంవత్సరాల ఆధారంగా పరిస్థితులు, ఖచ్చితమైన అంచనా కాదు.', copied: 'కాపీ అయింది', shareHead: 'అన్నదృష్టి',
    pictures: { sow_on_time: 'సమయానికి విత్తండి', save_water: 'నీటిని ఆదా చేయండి', insurance: 'పంట బీమా', dry_spell: 'వర్షం తక్కువగా ఉండవచ్చు', heat: 'వేడి ఎక్కువగా ఉండవచ్చు' },
  },
  en: {
    title: 'Ask by speaking', intro: 'Press and hold the button below, then speak. Or tap one of these questions:',
    greeting: 'Hello. Press and hold the button and ask. I will answer for your district.',
    listening: 'Listening…', releaseToSend: 'Let go of the button when you finish', cancel: 'Cancel',
    youAsked: 'You asked', yes: 'Yes', noAgain: 'No, again', orSayYes: 'Or say your answer',
    thinking: 'OK, let me check…', stillThinking: 'This is taking a little longer…', stop: 'Stop',
    replay: 'Replay', slower: 'Slower', share: 'Share', next: 'Next',
    more: 'Anything else?', person: 'Talk to a person', callCentre: 'Kisan Call Centre',
    missed: 'Sorry, I did not catch that.', missedHelp: 'Hold the phone near your mouth and try again, or call the Kisan Call Centre. The call is free.', sayAgain: 'Say it again',
    tapToTalk: 'Hold to talk', release: 'Let go to send', stopListening: 'Let go to send', wait: 'Please wait…', speakingStop: 'Stop',
    typeInstead: 'Type instead', typeLabel: 'Type your question', send: 'Send', typePlaceholder: 'e.g. What should I sow this time?',
    micDenied: 'Microphone access is blocked. Turn it on in your phone settings, or type your question below.', micUnsupported: 'This phone cannot record audio. Please type your question.',
    netError: 'No answer came back. Check your network and try again. Your question is saved.', retry: 'Try again',
    pickDistrict: 'Choose your district', language: 'Language',
    examples: ['What should I sow this time?', 'How do I insure my crop?', 'How will the rain be?'],
    scenarios: 'Scenarios built from past years, not exact forecasts.', copied: 'Copied', shareHead: 'AnnaDrishti',
    pictures: { sow_on_time: 'Sow on time', save_water: 'Save water', insurance: 'Crop insurance', dry_spell: 'Rain may be low', heat: 'May be hotter' },
  },
}

// ---- live (voice-to-voice) mode copy
export interface LiveStrings {
  modeTalk: string; modeHold: string; modeLabel: string
  title: string; intro: string; start: string; connecting: string; connectingWords: string
  listening: string; speaking: string; mute: string; unmute: string; muted: string; end: string
  left: string; typeInstead: string; typeLabel: string; typePlaceholder: string; send: string
  you: string; advisor: string; fromData: string; checkNumber: (n: string) => string
  handoff: string; busy: string; micDenied: string; micUnsupported: string; lost: string
  endedTitle: string; endedLimit: string; adviceHead: string; noAdvice: string; share: string; copied: string; again: string
  pickDistrict: string; language: string; shareHead: string; step: string; next: string
  pictures: Record<string, string>
}

// needs native-speaker review (all hi/mr/te strings below)
export const LIVE: Record<VoiceLang, LiveStrings> = {
  hi: {
    modeTalk: 'बात करें', modeHold: 'दबाकर बोलें', modeLabel: 'पूछने का तरीका',
    title: 'सलाहकार से बात करें', intro: 'बटन दबाइए और सीधे बोलिए। सलाहकार आपके ज़िले के आँकड़ों से जवाब देगा।',
    start: 'बात शुरू करें', connecting: 'जुड़ रहे हैं', connectingWords: 'जुड़ रहे हैं…',
    listening: 'सुन रहे हैं', speaking: 'सलाहकार बोल रहा है', mute: 'माइक बंद', unmute: 'माइक चालू', muted: 'माइक बंद है', end: 'बात ख़त्म करें',
    left: 'बाकी', typeInstead: 'लिखकर पूछें', typeLabel: 'अपना सवाल लिखिए', typePlaceholder: 'जैसे: इस बार क्या बोऊँ?', send: 'भेजें',
    you: 'आप', advisor: 'सलाहकार', fromData: 'ज़िले के आँकड़ों से', checkNumber: (n) => `कृपया जाँच लें: ${n} आँकड़ों से नहीं था`,
    handoff: 'किसान कॉल सेंटर को फ़ोन करें', busy: 'अभी बात करने की सेवा व्यस्त है। आप दबाकर बोलकर पूछ सकते हैं।',
    micDenied: 'माइक की अनुमति बंद है। फ़ोन की सेटिंग में चालू कीजिए, या दबाकर बोलने वाला तरीका चुनिए।', micUnsupported: 'यह फ़ोन सीधी बात नहीं कर सकता। दबाकर बोलिए।',
    lost: 'कनेक्शन टूट गया।',
    endedTitle: 'बात पूरी हुई', endedLimit: 'समय पूरा हो गया।', adviceHead: 'सलाह', noAdvice: 'कोई सलाह दर्ज नहीं हुई।', share: 'भेजें', copied: 'नक़ल हो गया', again: 'फिर बात करें',
    pickDistrict: 'अपना ज़िला चुनिए', language: 'भाषा', shareHead: 'अन्नदृष्टि', step: 'देख रहे हैं', next: 'आप यह भी पूछ सकते हैं',
    pictures: { sow_on_time: 'समय पर बोइए', save_water: 'पानी बचाइए', insurance: 'फसल बीमा', dry_spell: 'बारिश कम रह सकती है', heat: 'गर्मी ज़्यादा पड़ सकती है' },
  },
  mr: {
    modeTalk: 'बोला', modeHold: 'दाबून बोला', modeLabel: 'विचारण्याची पद्धत',
    title: 'सल्लागाराशी बोला', intro: 'बटण दाबा आणि थेट बोला. सल्लागार तुमच्या जिल्ह्याच्या आकडेवारीतून उत्तर देईल.',
    start: 'बोलणे सुरू करा', connecting: 'जोडत आहोत', connectingWords: 'जोडत आहोत…',
    listening: 'ऐकत आहोत', speaking: 'सल्लागार बोलत आहे', mute: 'माइक बंद', unmute: 'माइक चालू', muted: 'माइक बंद आहे', end: 'बोलणे संपवा',
    left: 'उरले', typeInstead: 'लिहून विचारा', typeLabel: 'तुमचा प्रश्न लिहा', typePlaceholder: 'उदा. यंदा काय पेरू?', send: 'पाठवा',
    you: 'तुम्ही', advisor: 'सल्लागार', fromData: 'जिल्ह्याच्या आकडेवारीतून', checkNumber: (n) => `कृपया तपासा: ${n} आकडेवारीतून नव्हता`,
    handoff: 'किसान कॉल सेंटरला फोन करा', busy: 'थेट बोलण्याची सेवा सध्या व्यस्त आहे. तुम्ही दाबून बोलून विचारू शकता.',
    micDenied: 'मायक्रोफोनची परवानगी बंद आहे. फोनच्या सेटिंगमध्ये चालू करा, किंवा दाबून बोलण्याची पद्धत निवडा.', micUnsupported: 'हा फोन थेट संभाषण करू शकत नाही. दाबून बोला.',
    lost: 'कनेक्शन तुटले.',
    endedTitle: 'बोलणे पूर्ण झाले', endedLimit: 'वेळ संपली.', adviceHead: 'सल्ला', noAdvice: 'कोणताही सल्ला नोंदवला नाही.', share: 'पाठवा', copied: 'कॉपी झाले', again: 'पुन्हा बोला',
    pickDistrict: 'तुमचा जिल्हा निवडा', language: 'भाषा', shareHead: 'अन्नदृष्टी', step: 'पाहत आहोत', next: 'तुम्ही हेही विचारू शकता',
    pictures: { sow_on_time: 'वेळेवर पेरा', save_water: 'पाणी वाचवा', insurance: 'पीक विमा', dry_spell: 'पाऊस कमी राहू शकतो', heat: 'उष्णता जास्त राहू शकते' },
  },
  te: {
    modeTalk: 'మాట్లాడండి', modeHold: 'నొక్కి పట్టండి', modeLabel: 'అడిగే పద్ధతి',
    title: 'సలహాదారుతో మాట్లాడండి', intro: 'బటన్ నొక్కి నేరుగా మాట్లాడండి. సలహాదారు మీ జిల్లా లెక్కల ఆధారంగా చెబుతారు.',
    start: 'మాట్లాడటం మొదలుపెట్టండి', connecting: 'కలుపుతున్నాం', connectingWords: 'కలుపుతున్నాం…',
    listening: 'వింటున్నాం', speaking: 'సలహాదారు మాట్లాడుతున్నారు', mute: 'మైక్ ఆఫ్', unmute: 'మైక్ ఆన్', muted: 'మైక్ ఆఫ్‌లో ఉంది', end: 'కాల్ ముగించండి',
    left: 'మిగిలింది', typeInstead: 'టైప్ చేసి అడగండి', typeLabel: 'మీ ప్రశ్న రాయండి', typePlaceholder: 'ఉదా: ఈసారి ఏం విత్తాలి?', send: 'పంపండి',
    you: 'మీరు', advisor: 'సలహాదారు', fromData: 'జిల్లా లెక్కల నుండి', checkNumber: (n) => `దయచేసి చూడండి: ${n} లెక్కల నుండి కాదు`,
    handoff: 'కిసాన్ కాల్ సెంటర్‌కు ఫోన్ చేయండి', busy: 'ప్రత్యక్ష సంభాషణ ఇప్పుడు బిజీగా ఉంది. మీరు నొక్కి పట్టి మాట్లాడి అడగవచ్చు.',
    micDenied: 'మైక్ అనుమతి ఆఫ్‌లో ఉంది. ఫోన్ సెట్టింగ్స్‌లో ఆన్ చేయండి, లేదా నొక్కి పట్టే పద్ధతి ఎంచుకోండి.', micUnsupported: 'ఈ ఫోన్‌లో ప్రత్యక్ష సంభాషణ కుదరదు. నొక్కి పట్టి మాట్లాడండి.',
    lost: 'కనెక్షన్ తెగిపోయింది.',
    endedTitle: 'కాల్ ముగిసింది', endedLimit: 'సమయం అయిపోయింది.', adviceHead: 'సలహా', noAdvice: 'సలహా ఏదీ నమోదు కాలేదు.', share: 'పంపండి', copied: 'కాపీ అయింది', again: 'మళ్లీ మాట్లాడండి',
    pickDistrict: 'మీ జిల్లాను ఎంచుకోండి', language: 'భాష', shareHead: 'అన్నదృష్టి', step: 'చూస్తున్నాం', next: 'మీరు ఇవి కూడా అడగవచ్చు',
    pictures: { sow_on_time: 'సమయానికి విత్తండి', save_water: 'నీటిని ఆదా చేయండి', insurance: 'పంట బీమా', dry_spell: 'వర్షం తక్కువగా ఉండవచ్చు', heat: 'వేడి ఎక్కువగా ఉండవచ్చు' },
  },
  en: {
    modeTalk: 'Talk', modeHold: 'Press and hold', modeLabel: 'How to ask',
    title: 'Talk to the advisor', intro: 'Tap the button and speak. The advisor answers from your district data.',
    start: 'Start talking', connecting: 'Connecting', connectingWords: 'Connecting…',
    listening: 'Listening', speaking: 'Advisor is speaking', mute: 'Mute', unmute: 'Unmute', muted: 'Microphone is off', end: 'End call',
    left: 'left', typeInstead: 'Type instead', typeLabel: 'Type your question', typePlaceholder: 'e.g. What should I sow this time?', send: 'Send',
    you: 'You', advisor: 'Advisor', fromData: 'From the district data', checkNumber: (n) => `Please check: ${n} was not from the data`,
    handoff: 'Call Kisan Call Centre 1800-180-1551', busy: 'Live talk is busy right now — you can still ask by pressing and holding.',
    micDenied: 'Microphone access is blocked. Turn it on in your phone settings, or use Press and hold.', micUnsupported: 'This phone cannot do live talk. Please use Press and hold.',
    lost: 'The connection dropped.',
    endedTitle: 'Call ended', endedLimit: 'Time limit reached.', adviceHead: 'Advice', noAdvice: 'No advice was recorded.', share: 'Share', copied: 'Copied', again: 'Talk again',
    pickDistrict: 'Choose your district', language: 'Language', shareHead: 'AnnaDrishti', step: 'Looking up', next: 'You can also ask',
    pictures: { sow_on_time: 'Sow on time', save_water: 'Save water', insurance: 'Crop insurance', dry_spell: 'Rain may be low', heat: 'May be hotter' },
  },
}

/** Keyword -> pictogram, matched on the agent's words. First match wins. */
export const PICTURE_WORDS: [string, RegExp][] = [
  ['insurance', /insur|बीमा|विमा|బీమా/i],
  ['dry_spell', /dry|drought|सूख|कोरड|పొడి|కరువు/i],
  ['heat', /heat|hot|गर्मी|उष्ण|वेड|వేడి/i],
  ['save_water', /water|irrigat|पानी|सिंचाई|पाणी|नీరు|నీటి/i],
  ['sow_on_time', /sow|बो[ईऊएओ]|बुवाई|पेर|पेरणी|విత్త/i],
]

/** Language picker "Auto" option, and the hint under it. // needs native-speaker review */
export const AUTO: Record<VoiceLang, { label: string; note: string }> = {
  hi: { label: 'अपने-आप', note: 'किसी भी भाषा में बोलिए, जवाब उसी भाषा में मिलेगा।' },
  mr: { label: 'आपोआप', note: 'कोणत्याही भाषेत बोला, उत्तर त्याच भाषेत मिळेल.' },
  te: { label: 'ఆటోమేటిక్', note: 'ఏ భాషలోనైనా మాట్లాడండి, అదే భాషలో జవాబు వస్తుంది.' },
  en: { label: 'Auto', note: 'Speak in any language; the answer comes in the same language.' },
}

/** Distress support card (live frame `support`): call buttons for free national helplines. Machine-drafted hi/mr/te. */
export const SUPPORT: Record<VoiceLang, { title: string; kcc: string; telemanas: string; emergency: string }> = {
  en: { title: 'Free help, any time', kcc: 'Kisan Call Centre · crop loss, relief, district office', telemanas: 'Tele-MANAS · if you feel low or hopeless', emergency: 'Emergency · if someone is in danger' },
  hi: { title: 'मुफ़्त मदद, कभी भी', kcc: 'किसान कॉल सेंटर · फसल नुकसान, राहत, ज़िला कार्यालय', telemanas: 'टेली-मानस · मन भारी या निराश लगे तो', emergency: 'आपातकाल · अगर किसी की जान को ख़तरा हो' },
  mr: { title: 'मोफत मदत, कधीही', kcc: 'किसान कॉल सेंटर · पीक नुकसान, मदत, जिल्हा कार्यालय', telemanas: 'टेली-मानस · मन उदास किंवा निराश वाटल्यास', emergency: 'आपत्कालीन · कोणाच्या जीवाला धोका असल्यास' },
  te: { title: 'ఉచిత సహాయం, ఎప్పుడైనా', kcc: 'కిసాన్ కాల్ సెంటర్ · పంట నష్టం, సహాయం, జిల్లా కార్యాలయం', telemanas: 'టెలి-మానస్ · మనసు బాగాలేకపోతే', emergency: 'అత్యవసరం · ఎవరికైనా ప్రాణాపాయం ఉంటే' },
}

// "What I know about your farm" strip (agent `profile` frames) and the generic tool-step label. Machine-drafted; needs native-speaker review.
export interface FarmStrings {
  title: string; empty: string; crops: string; water: string; land: string; stage: string; looking: string
  waterV: Record<string, string>; landV: Record<string, string>; stageV: Record<string, string>
}
export const FARM: Record<VoiceLang, FarmStrings> = {
  en: {
    title: 'What I know about your farm', empty: 'I will fill this in as we talk.', crops: 'Crops', water: 'Water', land: 'Land', stage: 'Stage', looking: 'Looking at your district’s data',
    waterV: { rainfed: 'Rainfed', irrigated: 'Irrigated', partial: 'Partly irrigated' },
    landV: { marginal: 'Less than 1 ha', small: '1 to 2 ha', medium_large: 'More than 2 ha' },
    stageV: { planning: 'Planning', sown: 'Sown', growing: 'Growing', flowering: 'Flowering', harvest: 'Harvest', harvested: 'Harvested' },
  },
  hi: {
    title: 'आपके खेत के बारे में मुझे क्या पता है', empty: 'बात करते हुए मैं इसे भरता जाऊँगा।', crops: 'फसलें', water: 'पानी', land: 'ज़मीन', stage: 'चरण', looking: 'आपके ज़िले के आँकड़े देख रहे हैं',
    waterV: { rainfed: 'बारिश पर निर्भर', irrigated: 'सिंचित', partial: 'आंशिक सिंचित' },
    landV: { marginal: '1 हेक्टेयर से कम', small: '1 से 2 हेक्टेयर', medium_large: '2 हेक्टेयर से ज़्यादा' },
    stageV: { planning: 'योजना', sown: 'बुवाई हो गई', growing: 'फसल बढ़ रही है', flowering: 'फूल आ रहे हैं', harvest: 'कटाई', harvested: 'कट चुकी' },
  },
  mr: {
    title: 'तुमच्या शेताबद्दल मला काय माहीत आहे', empty: 'बोलताना मी हे भरत जाईन.', crops: 'पिके', water: 'पाणी', land: 'जमीन', stage: 'टप्पा', looking: 'तुमच्या जिल्ह्याची आकडेवारी पाहत आहोत',
    waterV: { rainfed: 'पावसावर अवलंबून', irrigated: 'सिंचित', partial: 'अंशतः सिंचित' },
    landV: { marginal: '1 हेक्टरपेक्षा कमी', small: '1 ते 2 हेक्टर', medium_large: '2 हेक्टरपेक्षा जास्त' },
    stageV: { planning: 'नियोजन', sown: 'पेरणी झाली', growing: 'पीक वाढत आहे', flowering: 'फुलोरा', harvest: 'कापणी', harvested: 'कापणी झाली' },
  },
  te: {
    title: 'మీ పొలం గురించి నాకు తెలిసింది', empty: 'మాట్లాడుతూ ఇది నింపుతాను.', crops: 'పంటలు', water: 'నీరు', land: 'భూమి', stage: 'దశ', looking: 'మీ జిల్లా సమాచారం చూస్తున్నాం',
    waterV: { rainfed: 'వర్షాధారం', irrigated: 'సాగునీటి సౌకర్యం', partial: 'కొంతవరకు సాగునీరు' },
    landV: { marginal: '1 హెక్టారు కంటే తక్కువ', small: '1 నుండి 2 హెక్టార్లు', medium_large: '2 హెక్టార్లకు పైగా' },
    stageV: { planning: 'ప్రణాళిక', sown: 'విత్తారు', growing: 'పెరుగుతోంది', flowering: 'పూత దశ', harvest: 'కోత', harvested: 'కోత అయింది' },
  },
}
