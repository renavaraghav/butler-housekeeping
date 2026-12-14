"""Whole-clause reuse of reviewed, local LLM routes. Unknown modifiers require fresh inference."""
import json
import re
import unicodedata
from pathlib import Path

ROUTES = json.loads(Path(__file__).with_name("common_routes.json").read_text(encoding="utf-8"))
LANGS = ("en", "hi", "ta", "te", "bn", "kn", "ml", "ja")
# Keep guest data out of this catalog. Every recognized clause has text in every UI language.
LABELS = {
    "towel": ("Towels", "तौलिए", "துண்டுகள்", "తువ్వాళ్లు", "তোয়ালে", "ಟವೆಲ್‌ಗಳು", "ടവലുകൾ", "タオル"),
    "drink": ("Water", "पानी", "தண்ணீர்", "నీళ్లు", "জল", "ನೀರು", "വെള്ളം", "水"),
    "water": ("Bottled water", "पानी की बोतलें", "தண்ணீர் பாட்டில்கள்", "నీళ్ల సీసాలు", "পানির বোতল", "ನೀರಿನ ಬಾಟಲಿಗಳು", "വെള്ളക്കുപ്പികൾ", "水のボトル"),
    "pillow": ("Pillows", "तकिए", "தலையணைகள்", "దిండ్లు", "বালিশ", "ದಿಂಬುಗಳು", "തലയിണകൾ", "枕"),
    "skip": ("Skip cleaning today", "आज सफाई न करें", "இன்று சுத்தம் செய்ய வேண்டாம்", "ఈ రోజు శుభ్రం చేయవద్దు", "আজ পরিষ্কার করবেন না", "ಇಂದು ಸ್ವಚ್ಛಗೊಳಿಸಬೇಡಿ", "ഇന്ന് വൃത്തിയാക്കേണ്ട", "本日の清掃は不要です"),
    "noise": ("AC making noise", "एसी से अजीब आवाज़ आ रही है", "ஏசியில் விநோத சத்தம் வருகிறது", "ఏసీ నుండి వింత శబ్దం వస్తోంది", "এসিতে অদ্ভুত আওয়াজ হচ্ছে", "ಎಸಿಯಿಂದ ವಿಚಿತ್ರ ಶಬ್ದ ಬರುತ್ತಿದೆ", "എസിയിൽ നിന്ന് വിചിത്രമായ ശബ്ദം വരുന്നു", "エアコンから異音がします"),
    "cooling": ("AC not cooling", "एसी ठंडा नहीं कर रहा है", "ஏசி குளிர்விக்கவில்லை", "ఏసీ చల్లబరచడం లేదు", "এসি ঠান্ডা করছে না", "ಎಸಿ ತಂಪಾಗುತ್ತಿಲ್ಲ", "എസി തണുപ്പിക്കുന്നില്ല", "エアコンが冷えません"),
    "clean": ("Clean the room", "कमरे की सफाई करें", "அறையை சுத்தம் செய்யவும்", "గదిని శుభ్రం చేయండి", "ঘর পরিষ্কার করুন", "ಕೊಠಡಿಯನ್ನು ಸ್ವಚ್ಛಗೊಳಿಸಿ", "മുറി വൃത്തിയാക്കുക", "部屋を清掃してください"),
    "leak": ("Bathroom tap leaking", "बाथरूम का नल टपक रहा है", "குளியலறைக் குழாயில் கசிவு", "బాత్రూమ్ కుళాయి లీక్ అవుతోంది", "বাথরুমের কল থেকে জল পড়ছে", "ಸ್ನಾನಗೃಹದ ನಲ್ಲಿಯಿಂದ ನೀರು ಸೋರುತ್ತಿದೆ", "കുളിമുറിയിലെ ടാപ്പ് ചോരുന്നു", "浴室の蛇口から水漏れ"),
    "shampoo": ("Shampoo", "शैम्पू", "ஷாம்பு", "షాంపూ", "শ্যাম্পু", "ಶಾಂಪೂ", "ഷാംപൂ", "シャンプー"),
    "soap": ("Soap", "साबुन", "சோப்பு", "సబ్బు", "সাবান", "ಸಾಬೂನು", "സോപ്പ്", "石鹸"),
    "sheets": ("Bed sheets", "चादरें", "படுக்கை விரிப்புகள்", "బెడ్ షీట్లు", "বিছানার চাদর", "ಹಾಸಿಗೆ ಚಾದರಗಳು", "കിടക്കവിരികൾ", "シーツ"),
}
DELIVER = ("Please bring", "कृपया लाएँ", "கொண்டு வரவும்", "తీసుకురండి", "অনুগ্রহ করে আনুন", "ದಯವಿಟ್ಟು ತನ್ನಿ", "ദയവായി എത്തിക്കുക", "お届けください")
CHECK = ("Please investigate", "कृपया जाँचें", "சரிபார்க்கவும்", "తనిఖీ చేయండి", "দয়া করে দেখুন", "ದಯವಿಟ್ಟು ಪರಿಶೀಲಿಸಿ", "പരിശോധിക്കുക", "確認してください")
EXTRA = ("Extra", "अतिरिक्त", "கூடுதல்", "అదనపు", "অতিরিক্ত", "ಹೆಚ್ಚುವರಿ", "അധിക", "追加")
FRESH = ("Fresh", "साफ़", "சுத்தமான", "శుభ్రమైన", "পরিষ্কার", "ಸ್ವಚ್ಛ", "വൃത്തിയുള്ള", "清潔な")

# Exact room prefixes and independently complete request patterns. No fuzzy keyword matches.
PREFIX = r"^(?:room\s*#?\s*{n}\b|कमरा\s*{n}(?: में)?|कमरे\s*{n} में|அறை\s*{n}(?:-?க்கு)?|గది\s*{n}(?:కి)?|{n} নম্বর ঘরের জন্য|রুম\s*{n}(?: এ)?|ಕೊಠಡಿ\s*{n}(?:ಕ್ಕೆ)?|{n}-ാം മുറിയിലേക്ക്|മുറി\s*{n}|{n}号室(?:に|です)?)\s*[:.,、।。-]?\s*"
ORDERS = (
    r"(?:(?:bring|send|deliver|provide|need|needs|i need|we need|i want|i would like|i'd like|can i have|could i have|can i get|could i get|could we have|may i have|can you bring|could you send)(?: me| us)? )?(?:please )?(?:(a|an|one|two|three|four|five|[1-9]\d?) )?(?:(extra|more|fresh) )?(towels?|pillows?|bottled water|water|water bottles?|bottles? of water|shampoo|soap|(?:bed ?)?sheets?)",
    r"(?:मुझे |हमें )?(?:(एक|दो|तीन|[1-9]\d?) )?(?:(अतिरिक्त|और) )?(तौलिये|तौलिए|तौलिया|पानी|तकिए|तकिया|पानी की बोतलें|पानी की बोतल|साबुन|शैम्पू)(?: चाहिए| भेजें| भेजिए| ला दीजिए| दें)?",
    r"(?:(ஒரு|இரண்டு|மூன்று|[1-9]\d?) )?(?:(கூடுதல்) )?(துண்டுகள்|துண்டு|தண்ணீர்|தலையணைகள்|தண்ணீர் பாட்டில்கள்|சோப்பு|ஷாம்பு)(?: வேண்டும்| அனுப்பவும்)?",
    r"(?:(ఒక|రెండు|మూడు|[1-9]\d?) )?(?:(అదనపు) )?(తువ్వాళ్లు|తువ్వాలు|నీళ్లు|దిండ్లు|నీళ్ల సీసాలు|సబ్బు|షాంపూ)(?: కావాలి| పంపండి)?",
    r"(?:(একটি|দুটি|দুই|তিনটি|[1-9]\d?(?:টি)?) )?(?:(অতিরিক্ত) )?(তোয়ালে|জল|বালিশ|পানির বোতল|সাবান|শ্যাম্পু)(?: চাই| দিন| পাঠান)?",
    r"(?:(ಒಂದು|ಎರಡು|ಮೂರು|[1-9]\d?) )?(?:(ಹೆಚ್ಚುವರಿ) )?(ಟವೆಲ್‌ಗಳು|ಟವೆಲ್ಗಳು|ನೀರು|ದಿಂಬುಗಳು|ನೀರಿನ ಬಾಟಲಿಗಳು|ಸಾಬೂನು|ಶಾಂಪೂ)(?: ಬೇಕು| ಕಳುಹಿಸಿ)?",
    r"(?:(ഒരു|രണ്ട്|മൂന്ന്|[1-9]\d?) )?(?:(അധിക) )?(ടവലുകൾ|വെള്ളം|തലയിണകൾ|വെള്ളക്കുപ്പികൾ|സോപ്പ്|ഷാംപൂ)(?: വേണം| തരൂ)?",
)
NUMBERS = {word: str(n) for n, words in enumerate((
    "a an one एक ஒரு ఒక একটি ಒಂದು ഒരു 一", "two दो இரண்டு రెండు দুটি দুই ಎರಡು രണ്ട് 二",
    "three तीन மூன்று మూడు তিনটি ಮೂರು മൂന്ന് 三", "four 四", "five 五"), 1) for word in words.split()}
NOUN = {label: key for key in ("drink", "towel", "pillow", "water", "soap", "shampoo", "sheets") for label in LABELS[key]}
NOUN.update(dict.fromkeys("तौलिये तौलिया துண்டு తువ్వాలు ಟವೆಲ್ಗಳು".split(), "towel"))
NOUN.update({"तकिया": "pillow", "पानी की बोतल": "water", "ペットボトルの水": "water"})
ACTIONS = {
    "skip": r"(?:(?:skip|no) (?:room )?cleaning today|(?:don't|do not) clean (?:my |the )?room today|आज सफाई नहीं चाहिए|आज सफ़ाई न करें|இன்று சுத்தம் செய்யாதீர்கள்|ఈరోజు శుభ్రం చేయవద్దు|ಇಂದು ಸ್ವಚ್ಛಗೊಳಿಸಬೇಡಿ|今日は掃除しないでください|今日は清掃不要です|今日は清掃をスキップしてください)",
    "noise": r"(?:the |my )?(?:ac|air conditioner) (?:is )?(?:making (?:a )?(?:strange |weird )?noise|noisy)|एसी से अजीब आवाज आ रही है|エアコンから変な音がします",
    "cooling": r"(?:the |my )?(?:ac|air conditioner) (?:is not|isn't|not) cooling",
    "clean": r"(?:clean|tidy|clean up) (?:the |my |our )?room|room cleaning",
    "leak": r"(?:the |my )?bathroom (?:tap|faucet) (?:is )?(?:leaking|dripping)",
}


def normalize(text):
    text = unicodedata.normalize("NFKC", text).lower().replace("’", "'")
    return " ".join("".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text).split())


def recognize(clause):
    clause = re.sub(r"^(?:please |कृपया |தயவுசெய்து |దయచేసి |দয়া করে |ದಯವಿಟ್ಟು |ദയവായി )", "", clause)
    clause = re.sub(r" please$", "", clause)
    for key, pattern in ACTIONS.items():
        if re.fullmatch(pattern, clause) or clause in map(normalize, LABELS[key]):
            return key, "", None
    for i, pattern in enumerate(ORDERS):
        match = re.fullmatch(pattern, clause)
        if not match:
            continue
        count, qualifier, noun = match.groups()
        if i == 0:
            key = next(k for k in ("towel", "pillow", "water", "shampoo", "soap", "sheet") if k in noun)
            if noun == "water":
                key = "drink"
            if key == "sheet":
                key = "sheets"
        else:
            key = NOUN.get(noun)
        if key:
            if not count and noun in ("towel", "pillow", "water bottle", "bottle of water",
                                      "तौलिया", "तकिया", "पानी की बोतल", "துண்டு"):
                count = "1"
            return key, count, qualifier
    match = re.fullmatch(r"(追加の)?(タオル|枕|水|水のボトル|ペットボトルの水|石鹸|シャンプー)(?:を)?(?:([一二三四五]|[1-9]\d?)[枚本個つ])?(?:お願いします|ください)?", clause)
    if match:
        extra, noun, count = match.groups()
        return NOUN[noun], count, extra


def match_message(text, room):
    text = re.sub(PREFIX.format(n=room), "", normalize(text.strip().replace("\n", ";")))
    text = re.sub(r", please$", " please", text)
    parts = re.split(r"\s*(?:[.!?।。！？;、\n]+|,? (?:and|और|மற்றும்|మరియు|এবং|ಮತ್ತು|കൂടാതെ) |,(?! please$))\s*", text.rstrip(".?!।。"))
    if not 1 <= len(parts) <= 16:
        return
    matches = []
    for part in parts:
        item = recognize(part)
        if not item or item[0] in {entry[0] for entry in matches}:
            return
        matches.append(item)
    return matches


def route(key):
    return ROUTES["water" if key == "drink" else key]


def copies(key, count, qualifier):
    quantity = NUMBERS.get(count, count or "").removesuffix("টি")
    versions = {}
    for i, lang in enumerate(LANGS):
        title = LABELS[key][i]
        if qualifier:
            title = (FRESH if qualifier == "fresh" else EXTRA)[i] + " " + title
        kind = route(key)["type"]
        if kind == "request":
            detail = DELIVER[i] + " · " + title + (" × " + quantity if quantity else "")
        elif kind == "complaint":
            detail = CHECK[i] + " · " + title
        else:
            detail = ROUTES[key]["example"] if lang == "en" else title
        versions[lang] = {"title": title, "description": detail}
    return versions

