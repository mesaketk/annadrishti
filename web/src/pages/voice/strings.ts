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
    pictures: { sow_on_time: 'समय पर बोइए', save_water: 'पानी बचाइए', insurance: 'फसल बीमा', dry_spell: 'सूखे का ख़तरा', heat: 'गर्मी का ख़तरा' },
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
    pictures: { sow_on_time: 'वेळेवर पेरा', save_water: 'पाणी वाचवा', insurance: 'पीक विमा', dry_spell: 'कोरड्या काळाचा धोका', heat: 'उष्णतेचा धोका' },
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
    pictures: { sow_on_time: 'సమయానికి విత్తండి', save_water: 'నీటిని ఆదా చేయండి', insurance: 'పంట బీమా', dry_spell: 'పొడి వాతావరణ ముప్పు', heat: 'వేడి ముప్పు' },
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
    pictures: { sow_on_time: 'Sow on time', save_water: 'Save water', insurance: 'Crop insurance', dry_spell: 'Dry spell risk', heat: 'Heat risk' },
  },
}
