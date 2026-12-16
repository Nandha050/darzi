import i18n from "i18next";
import { initReactI18next } from "react-i18next";
const rows = `Home|హోమ్|होम
Speech|మాట్లాడే భాష|बोलने की भाषा
Auto detect|ఆటో|स्वतः पहचानें
Speak again|మళ్లీ మాట్లాడండి|फिर बोलें
Mic off|మైక్ ఆఫ్|माइक बंद
pausedHint|మళ్లీ మాట్లాడటానికి మైక్ నొక్కండి.|फिर बोलने के लिए माइक दबाएँ।
incomplete|కొన్ని మాటలు స్పష్టంగా వినిపించలేదు. వచనాన్ని సరిచేయండి లేదా మళ్లీ చెప్పండి.|कुछ शब्द साफ़ नहीं सुनाई दिए। लिखे शब्द सुधारें या फिर से बोलें।
unclear|స్పష్టంగా వినిపించలేదు. మళ్లీ చెప్పండి.|साफ़ सुनाई नहीं दिया। दोबारा बोलें।
Original transcript|అసలు సంభాషణ|मूल बातचीत
chest|ఛాతీ|छाती
shoulder|భుజం|कंधा
length|పొడవు|लंबाई
waist|నడుము|कमर
sleeve|చేయి|आस्तीन
neck|మెడ|गला
Edit transcript|మాటలు సరిచేయండి|बोले हुए शब्द सुधारें
Finish|పూర్తి|पूरा करें
listeningHint|మీకు నచ్చిన క్రమంలో చెప్పండి లేదా ప్రశ్న అడగండి. చివర్లో “ఆపు” లేదా “ఓవర్” అనండి.|किसी भी क्रम में बताएँ या सवाल पूछें। अंत में “स्टॉप” या “ओवर” कहें।
typing|టైప్ చేయండి|लिखें
Type a command|ఆదేశం టైప్ చేయండి|निर्देश लिखें
Send|పంపు|भेजें
voiceUnavailable|వాయిస్ అందుబాటులో లేదు. టైప్ చేయండి లేదా Chrome వాడండి.|आवाज़ उपलब्ध नहीं है। लिखें या Chrome इस्तेमाल करें।
localFallback|సర్వం అందుబాటులో లేదు. ఈ పరికరంలోనే వింటున్నాను.|सर्वम उपलब्ध नहीं है। अब इसी डिवाइस पर सुन रहा हूँ।
sarvamKey|backend/.env లో SARVAM_API_KEY తనిఖీ చేయండి.|backend/.env में SARVAM_API_KEY जाँचें।
sarvamError|Sarvam కనెక్షన్ విఫలమైంది.|Sarvam कनेक्शन विफल हुआ।
commandExample|కొత్త కస్టమర్ రాము, ఒక షర్టు, ఛాతీ 38 అంగుళాలు, మొత్తం 900, రేపు|नया ग्राहक राम, एक शर्ट, छाती 38 इंच, कुल 900, कल
Orders|ఆర్డర్లు|ऑर्डर
Customers|కస్టమర్లు|ग्राहक
New order|కొత్త ఆర్డర్|नया ऑर्डर
Speak to manage your orders.|మాట్లాడి ఆర్డర్లను నిర్వహించండి.|बोलकर ऑर्डर संभालें।
Start speaking|మాట్లాడండి|बोलना शुरू करें
Try saying|ఇలా అడగండి|ऐसे पूछें
Who has a delivery today?|ఈరోజు ఎవరి ఆర్డర్లు ఇవ్వాలి?|आज किसकी डिलीवरी है?
Show Ravi’s measurements|రవి కొలతలు చూపించు|रवि का नाप दिखाओ
Pending orders|పెండింగ్ ఆర్డర్లు|बाकी ऑर्डर
Due today|ఈరోజు డెలివరీలు|आज की डिलीवरी
Overdue|గడువు దాటినవి|देरी वाले
Outstanding|బకాయిలు|बकाया
Recent orders|ఇటీవలి ఆర్డర్లు|हाल के ऑर्डर
Upcoming deliveries|రాబోయే డెలివరీలు|आगामी डिलीवरी
View all|అన్నీ చూడండి|सभी देखें
All|అన్నీ|सभी
Name or phone|పేరు లేదా ఫోన్|नाम या फ़ोन
Name|పేరు|नाम
Phone|ఫోన్|फ़ोन
Address|చిరునామా|पता
Delivery|డెలివరీ|डिलीवरी
Total|మొత్తం|कुल
Advance|అడ్వాన్స్|अग्रिम
Paid|చెల్లించారు|भुगतान
Balance|బాకీ|शेष
Notes|గమనికలు|टिप्पणी
Status|స్థితి|स्थिति
Garment|దుస్తులు|कपड़ा
Quantity|సంఖ్య|संख्या
Instructions|సూచనలు|निर्देश
Unit|యూనిట్|इकाई
Measurement|కొలత|नाप
Add measurement|కొలత చేర్చండి|नाप जोड़ें
Add garment|దుస్తులు చేర్చండి|कपड़ा जोड़ें
Review|సమీక్షించండి|जाँचें
Confirm|నిర్ధారించండి|पुष्टि करें
Cancel|రద్దు|रद्द करें
Edit|మార్చండి|बदलें
Before|ముందు|पहले
After|తర్వాత|बाद में
Record payment|చెల్లింపు నమోదు|भुगतान दर्ज करें
Payments|చెల్లింపులు|भुगतान
Repeat order|మళ్లీ ఆర్డర్|दोहराएँ
Saved|నమోదైంది|सहेजा गया
No records|వివరాలు లేవు|कोई रिकॉर्ड नहीं
Mute|మ్యూట్|म्यूट
Unmute|అన్‌మ్యూట్|अनम्यूट
End|ముగించు|समाप्त
connecting|కనెక్ట్ అవుతోంది|जुड़ रहा है
listening|వింటున్నాను|सुन रहा हूँ
speaking|మాట్లాడుతున్నాను|बोल रहा हूँ
working|పరిశీలిస్తున్నాను|जाँच रहा हूँ
key|వాయిస్ కోసం backend/.env లో GEMINI_API_KEY చేర్చండి.|आवाज़ के लिए backend/.env में GEMINI_API_KEY जोड़ें।
permission|మైక్ అనుమతి ఇవ్వండి.|माइक की अनुमति दें।
connection|కనెక్షన్ విఫలమైంది. మళ్లీ ప్రయత్నించండి.|कनेक्शन विफल। फिर कोशिश करें।
freeTier|ఈ ప్రాజెక్టుకు Gemini ఉచిత సేవ అందుబాటులో లేదు. అర్హత ఉన్న ప్రాజెక్టు కీని backend/.env లో పెట్టండి.|इस प्रोजेक्ट के लिए Gemini की मुफ़्त सेवा उपलब्ध नहीं है। backend/.env में योग्य प्रोजेक्ट की कुंजी डालें।
invalidKey|Gemini కీ లేదా అనుమతులను తనిఖీ చేయండి.|Gemini कुंजी और अनुमतियाँ जाँचें।
liveModel|Gemini Live మోడల్ లేదా కనెక్షన్ చిరునామా అందుబాటులో లేదు.|Gemini Live मॉडल या कनेक्शन का पता उपलब्ध नहीं है।
quota|వాయిస్ పరిమితి ముగిసింది.|वॉइस सीमा पूरी हुई।
idle|సంభాషణ ముగిసింది|सत्र समाप्त
pending|పెండింగ్|बाकी
in_progress|కుట్టుతున్నారు|सिलाई जारी
ready|సిద్ధం|तैयार
delivered|ఇచ్చేశారు|दिया गया
cancelled|రద్దయింది|रद्द
shirt|షర్టు|शर्ट
pant|ప్యాంటు|पैंट
blouse|బ్లౌజ్|ब्लाउज़
kurta|కుర్తా|कुर्ता
salwar|సల్వార్|सलवार
other|ఇతర|अन्य
Check details|వివరాలు తనిఖీ చేయండి|विवरण जाँचें
Payment exceeds total or remaining balance|చెల్లింపు బకాయి కంటే ఎక్కువ|भुगतान बकाया से ज़्यादा है
Existing customer|పాత కస్టమర్|पुराना ग्राहक
New customer|కొత్త కస్టమర్|नया ग्राहक
Remove|తొలగించు|हटाएँ
Today|ఈరోజు|आज
Tomorrow|రేపు|कल`
  .split("\n")
  .map((x) => x.split("|"));
const resources = Object.fromEntries(
  ["en", "te", "hi"].map((k, i) => [
    k,
    { translation: Object.fromEntries(rows.map((r) => [r[0], r[i]])) },
  ]),
);
Object.assign(resources.en.translation, {
  pausedHint:
    "The mic is off. Tap Speak again for a correction, confirmation or another question.",
  incomplete: "I missed part of that. Edit the transcript or tap Speak again to repeat the full request.",
  unclear:
    "I couldn’t hear that clearly. Try again or select your speech language.",
  listeningHint:
    "Tell me the details in any order or ask a question. Say “stop” or “over” when you’re done.",
  typing: "Type a command",
  localError:
    "Local recognition failed. Type below or check the Whisper installation.",
  commandExample:
    "Try “New order for Nanda, one shirt, chest 38 inches, total 900, advance 200, delivery tomorrow”",
  voiceUnavailable:
    "Speech recognition is unavailable. Type below or try Chrome with microphone access.",
  localFallback: "Sarvam is unavailable. Listening with local Whisper.",
  sarvamKey:
    "Check SARVAM_API_KEY in backend/.env or choose VOICE_PROVIDER=browser.",
  sarvamError:
    "Sarvam could not process this turn. Check the service and retry.",
  key: "For voice, set GEMINI_API_KEY in backend/.env and try again. You can still use New order.",
  permission: "Allow microphone access and retry.",
  connection: "Connection failed. Check the server and retry.",
  quota: "Voice quota exhausted. Try later.",
  freeTier:
    "Google says this project cannot use the Gemini free tier. Set GEMINI_API_KEY in backend/.env to a key from an eligible project, then retry.",
  invalidKey:
    "Google rejected access. Check the Gemini API key and its permissions in AI Studio.",
  liveModel:
    "Gemini Live endpoint or model unavailable. Check GEMINI_LIVE_MODEL and the API version.",
  idle: "Session ended",
  in_progress: "In progress",
  working: "Checking records",
});
i18n.use(initReactI18next).init({
  resources,
  lng: localStorage.lang || "en",
  fallbackLng: "en",
  keySeparator: false,
  interpolation: { escapeValue: false },
});
export default i18n;
