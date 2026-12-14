"""Low-latency single-issue classification on the optional local Qwen server."""
import logging
import re
from functools import lru_cache
from math import isfinite

import httpx

from . import common

# Each language supplies pairs of clues: equipment + fault, amenity + delivery,
# cleaning + refusal. A matching pair alone never creates a task.
CLUES = {
    "en": (
        r"\b(?:shower|drain|tap|faucet|sink|toilet|pipe|light|lamp|bulb|fan|dryer|kettle|heater|ac|air conditioner|tv|television|remote|fridge|socket|outlet|lock|safe|thermostat|curtains?|blinds?|door|window|iron|phone)\b",
        r"\b(?:clogged|blocked|dripping|leaking|broken|cracked|stuck|jammed|flickering|overflowing|malfunctioning|dead|keeps (?:switching|turning|shutting) off|(?:isn't|not|stopped) working|won't (?:work|start|open|close|drain|turn on|turn off)|doesn't work|not draining)\b",
        r"\b(?:blankets?|duvets?|pillowcases?|pillow covers?|pillow cases?|robes?|bathrobes?|slippers?|bath mats?|towels?|pillows?|sheets?|tissues?|toothpaste|toothbrush(?:es)?|toilet paper|toiletries|water|shampoo|soap|hangers?|adapters?|chargers?|shaving kits?|irons?|cribs?|razors?|combs?)\b",
        r"\b(?:bring|send|deliver|drop off|could (?:i|we) (?:get|have)|can (?:i|we) (?:get|have)|i need|we need|would like)\b",
        r"\b(?:clean(?:ing)?|housekeeping|tidy|vacuum|make the bed)\b",
        r"\b(?:skip|don't|do not|no need to|please avoid|no housekeeping)\b",
    ),
    "hi": (
        "शावर|नल|सिंक|पंखा|एसी|लाइट|बल्ब|टीवी|शौचालय|नाली|गीजर|दरवाजा",
        "टपक|लीक|खराब|काम नहीं कर|बंद हो|नहीं चल|जाम|नहीं जल",
        "कंबल|कम्बल|तौलिए|तौलिया|तकिय|चादर|साबुन|शैम्पू|पानी|चप्पल|ब्रश",
        "भेज|ला दें|ला दीजिए|चाहिए|दिलवा|ले आइए", "सफाई|सफ़ाई|साफ़|साफ कर", "मत |न करें|न कीजिए|नहीं चाहिए|नहीं करना"),
    "ta": (
        "விசிறி|குழாய்|விளக்கு|ஏசி|குளிர்சாதன|தொலைக்காட்சி|கழிப்பறை|வடிகால்",
        "வேலை செய்யவில்லை|கசிகிறது|பழுது|சொட்டுகிறது|அடைப்பு|எரியவில்லை",
        "போர்வை|தலையணை|துண்டு|தண்ணீர்|சோப்பு|ஷாம்பு|விரிப்பு|செருப்பு",
        "அனுப்ப|கொண்டு வர|வேண்டும்|கொடுக்க", "சுத்தம்|தூய்மை", "வேண்டாம்|செய்யாதீ|தேவையில்லை"),
    "te": (
        "ఫ్యాన్|లైట్|కుళాయి|బల్బ్|ఏసీ|టీవీ|షవర్|డ్రైన్|సింక్",
        "వెలగడం లేదు|పని చేయడం లేదు|కారుతోంది|లీక్|పాడైంది|పనిచేయడం లేదు",
        "దుప్పట|దుప్పట్ల|తువ్వా|దిండ|సబ్బు|నీళ్లు|బెడ్ షీట|షాంపూ",
        "పంప|తీసుకు|కావాలి|ఇవ్వ", "శుభ్రం|క్లీనింగ్", "వద్దు|అక్కర్లేదు|వసరం లేదు"),
    "bn": (
        "এসি|পাখা|ফ্যান|বাতি|লাইট|কল|টিভি|সিঙ্ক|শাওয়ার",
        "পড়ছে|লিক|খারাপ|কাজ করছে না|জ্বলছে না|চলছে না|বন্ধ হয়ে",
        "কম্বল|তোয়ালে|বালিশ|চাদর|জল|পানি|সাবান|শ্যাম্পু",
        "পাঠা|দিন|দেবেন|চাই|আনতে", "পরিষ্কার|সাফাই", "করবেন না|দরকার নেই|লাগবে না"),
    "kn": (
        "ಫ್ಯಾನ್|ನಲ್ಲ|ದೀಪ|ಲೈಟ್|ಎಸಿ|ಟಿವಿ|ಶವರ್|ಸಿಂಕ್",
        "ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ|ಸೋರುತ್ತಿದೆ|ಉರಿಯುತ್ತಿಲ್ಲ|ಕೆಟ್ಟಿದೆ|ಹಾಳಾಗಿದೆ",
        "ಹೊದಿಕೆ|ಕಂಬಳಿ|ದಿಂಬ|ಟವೆಲ್|ಸಾಬೂನು|ನೀರ|ಶಾಂಪೂ|ಚಾದರ",
        "ಕಳುಹಿಸ|ತನ್ನಿ|ಬೇಕಿದೆ|ಬೇಕು|ತರಬಹುದ", "ಸ್ವಚ್ಛ|ಕ್ಲೀನಿಂಗ್", "ಬೇಡಿ|ಬೇಡ|ಅಗತ್ಯವಿಲ್ಲ"),
    "ml": (
        "ഫാൻ|ടാപ്പ്|ലൈറ്റ്|വിളക്ക്|എസി|ടിവി|ഷവർ|സിങ്ക്",
        "ചോരുന്നു|പ്രവർത്തിക്കുന്നില്ല|കത്തുന്നില്ല|കേടായ|ഒഴുകുന്നില്ല",
        "പുതപ്പ|തലയിണ|ടവൽ|ടവല|സോപ്പ്|വെള്ളം|ഷാംപൂ|വിരി",
        "കൊണ്ടുവര|തരൂ|വേണം|അയക്ക", "വൃത്തിയാ|ക്ലീനിംഗ്", "രുത്|വേണ്ട|ആവശ്യമില്ല"),
    "ja": (
        "洗面台|排水|蛇口|エアコン|照明|電気|電球|テレビ|ドライヤー|シャワー|トイレ|冷蔵庫|暖房|ドア|扇風機",
        "流れません|流れない|詰ま|つまって|故障|壊れ|使えま|動か|つかない|つきません|漏れ|点か",
        "毛布|枕|タオル|シーツ|歯ブラシ|スリッパ|石鹸|シャンプー|バスローブ",
        "お願い|届け|持って|ください|欲しい", "清掃|掃除", "不要|いりません|しないで|必要ありません"),
}

# A qualified or compound message needs a full extraction, even if one signal matches.
COMPLEX = re.compile(
    r"[<>;\n,、，]|\b(?:if|unless|except|instead|and|or|but|also|urgent(?:ly)?|immediately|emergency|asap|ignore|cancel|already|fixed|resolved|now works|right now)\b"
    r"|और|लेकिन|तुरंत|तुरन्त|மற்றும்|உடனே|మరియు|వెంటనే|এবং|জরুরি|ಮತ್ತು|ತಕ್ಷಣ|കൂടാതെ|ഉടൻ|それと|至急|すぐ|緊急")
NEGATED_ORDER = re.compile(
    r"\b(?:no|not|never|don't|without|avoid|stop|didn't|haven't|missing|wasn't|hasn't|wrong|dirty|stained|torn)\b"
    r"|नहीं|मत | न |வேண்டா|இல்லை|వద్దు|లేదు| না|নেই|ಬೇಡ|ಇಲ್ಲ|വേണ്ട|ഇല്ല|രുത്|不要|いらな|いりません|ないで")
FOLLOW_UP = re.compile(r"\.\s*(?:(?:could|can|would) you |please )?(?:send someone to )?(?:fix (?:it|this)|take a look|check it)[.?]?$")
TITLES = {
    1: ("Maintenance issue", "मरम्मत की समस्या", "பராமரிப்புச் சிக்கல்", "మరమ్మతు సమస్య", "মেরামতের সমস্যা", "ನಿರ್ವಹಣೆ ಸಮಸ್ಯೆ", "അറ്റകുറ്റപ്പണി", "設備の不具合"),
    2: ("Room supplies", "कमरे का सामान", "அறைக்கான பொருட்கள்", "గదికి కావలసిన వస్తువులు", "ঘরের সামগ্রী", "ಕೊಠಡಿಯ ಸಾಮಗ್ರಿಗಳು", "മുറിയിലേക്കുള്ള സാധനങ്ങൾ", "備品のリクエスト"),
    3: ("Cleaning preference", "सफाई की पसंद", "சுத்தம் செய்வது குறித்த விருப்பம்", "శుభ్రత ప్రాధాన్యత", "পরিষ্কার সংক্রান্ত পছন্দ", "ಸ್ವಚ್ಛತೆಯ ಆದ್ಯತೆ", "ശുചീകരണ നിർദേശം", "清掃の希望"),
}
HINTS = {1: "equipment failure", 2: "supply delivery", 3: "decline cleaning"}
ACTIONS = {1: "repair", 2: "bring", 3: "skip"}
LABELS = (*ACTIONS.values(), "other")
ROUTES = {1: ("complaint", "Maintenance"), 2: ("request", "Housekeeping"), 3: ("note", "Housekeeping")}
PROMPT = """<|im_start|>system
Hotel: classify by action. repair = malfunction, bring = supply delivery, skip = decline cleaning, other = unclear or mixed.<|im_end|>
<|im_start|>user
"""


def candidate(text, language):
    if len(text) > 190 or COMPLEX.search(text):
        return
    clause = FOLLOW_UP.sub("", text) if language == "en" else text
    if re.search(r"[.!?।。！？]", clause.rstrip(".!?।。！？")):
        return
    terms = CLUES[language]
    equipment, fault, supply, delivery, cleaning, skip = [bool(re.search(term, clause)) for term in terms]
    if language == "en":
        if re.search(r"\b(?:no longer|never|not (?!working|draining|clean|tidy|vacuum|make)|isn't (?!working)|don't skip|do not skip|stop|only if|refund|yesterday|promise|someone said|too late|late delivery|no need to bring|failed to|forgot to|ordered|asked|didn't|hasn't|haven't)\b", clause):
            return
        if skip and not re.search(r"\b(?:skip (?:the |room )?cleaning|(?:do not|don't|no need to|please avoid) (?:clean|tidy|vacuum|make the bed)|no housekeeping)\b", clause):
            return
    # Water also occurs in descriptions of leaks. Japanese polite requests
    # often end with ください even when the instruction is to skip cleaning.
    if equipment and fault and not (cleaning or skip or (supply and delivery)):
        return 1
    if supply and delivery and not (fault or cleaning or skip or NEGATED_ORDER.search(clause)):
        return 2
    if cleaning and skip and not (equipment or fault or supply):
        return 3


def agrees(data, hint):
    # Require a majority of the token probability mass and agreement with both textual clues.
    predictions = data["completion_probabilities"][0]["top_probs"]
    scores = {p["token"]: p["prob"] for p in predictions}
    if len(predictions) != len(LABELS) or set(scores) != set(LABELS):
        return False
    if not all(isfinite(value) and 0 <= value <= 1 for value in scores.values()):
        return False
    return abs(sum(scores.values()) - 1) < 0.001 and scores[ACTIONS[hint]] >= 0.60


@lru_cache(maxsize=1)
def local_client():
    # Keep the connection open between submissions. A cold CPU can briefly
    # exceed five seconds, and restarting extraction on the larger model costs more.
    return httpx.Client(base_url="http://127.0.0.1:8091", trust_env=False,
                        timeout=httpx.Timeout(12, connect=1))


@lru_cache(maxsize=128)
def infer(hotel_id, original, hint):
    prompt = (PROMPT + original + "\nTranslated keywords: " + HINTS[hint]
              + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\nAction: ")
    # Equal logit offsets isolate the four single-token labels without changing their
    # relative odds. The sampled token is ignored. Check the whole distribution.
    payload = dict(prompt=prompt, temperature=1, top_k=0, top_p=1, min_p=0, n_predict=1,
                   logit_bias=[[label, 60.0] for label in LABELS], n_probs=len(LABELS), post_sampling_probs=True)
    response = local_client().post("/completion", json=payload)
    data = response.raise_for_status().json()
    return hint if agrees(data, hint) else None


def classify(original, room, hotel_id):
    from .intake import ExtractedItem, SCRIPT_RANGES
    text = re.sub(common.PREFIX.format(n=room), "", common.normalize(original))
    # Bengali also uses the Devanagari danda as sentence punctuation.
    # Only letters should count towards identifying a second script.
    letters = {ord(c) for c in text if c.isalpha()}
    scripts = [lang for lang, ranges in SCRIPT_RANGES.items()
               if any(low <= point <= high for point in letters for low, high in ranges)]
    if len(scripts) > 1 or "\n" in original or not text:
        return
    source = scripts[0] if scripts else "en"
    hint = candidate(text, source)
    if not hint:
        return
    try:
        label = infer(hotel_id, original.strip(), hint)
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        logging.getLogger("butler.intake").info("Using full extraction after local classifier failure")
        return
    if not label:
        return
    kind, team = ROUTES[label]
    title = TITLES[label][common.LANGS.index(source)]
    item = ExtractedItem(room_number=room, type=kind, team=team, priority="normal",
                         title=title, description=original.strip())
    # Store the original in its actual language. Other UI languages use the standard translator.
    item._copies = {source: {"title": title, "description": item.description}}
    return item

