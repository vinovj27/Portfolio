"""Text normalisation shared by the Python indexer and the browser runtime (app.js mirrors it exactly)."""
import re
import unicodedata

STOPWORDS = frozenset("""
a about above after again all am an and any are as at be because been before being below between both but by
can could did do does doing down during each few for from further get got had has have having he her here hers
him his how i if in into is it its itself just me more most my myself no nor not now of off on once only or other
our ours out over own same she should so some such than that the their them then there these they this those
through to too under until up very was we were what when where which while who whom why will with would you your
yours u im ive id dont can't cant wont isnt arent hi hey hello please thanks thank tell know want need help much
many also really still even ever way thing things anything something someone anyone go going
buy find best good near nearby look looking show list kind type okay sure should which umbc saying said
""".split())

PHRASES = {
    "social security number": "ssn",
    "social security": "ssn",
    "curricular practical training": "cpt",
    "optional practical training": "opt",
    "duration of status": "ds",
    "d/s": "ds",
    "i-20": "i20",
    "i 20": "i20",
    "i-94": "i94",
    "i 94": "i94",
    "i-901": "i901",
    "i-765": "i765",
    "i-983": "i983",
    "i-515a": "i515a",
    "ds-160": "ds160",
    "h-1b": "h1b",
    "f-1": "f1",
    "f1 visa": "f1 visa",
    "j-1": "j1",
    "e-verify": "everify",
    "drivers license": "license driving",
    "driver's license": "license driving",
    "driving licence": "license driving",
    "state id": "stateid",
    "travel ban": "travelban proclamation",
    "green card": "greencard",
    "retriever card": "retrievercard",
    "meal plan": "mealplan",
    "student id": "retrievercard",
    "health insurance": "insurance health",
    "part time": "parttime",
    "part-time": "parttime",
    "full time": "fulltime",
    "full-time": "fulltime",
}

SYNONYMS = {
    "ssn": ["ssn"], "sim": ["phone"], "cellphone": ["phone"], "mobile": ["phone"], "cell": ["phone"],
    "apartment": ["housing"], "apartments": ["housing"], "dorm": ["housing", "residence"], "dorms": ["housing"],
    "rent": ["housing"], "accommodation": ["housing"], "roommate": ["housing"], "live": ["housing"], "stay": ["housing"],
    "gym": ["rac", "fitness"], "workout": ["rac", "fitness"], "exercise": ["rac", "fitness"],
    "food": ["dining", "grocery"], "eat": ["dining"], "groceries": ["grocery"], "halal": ["grocery"],
    "indian": ["grocery", "international"], "doctor": ["health", "care"], "sick": ["health", "care", "medical"], "ill": ["health"],
    "hospital": ["emergency", "health"], "therapy": ["counseling"], "therapist": ["counseling"], "stress": ["counseling"],
    "anxiety": ["counseling"], "depressed": ["counseling"], "lonely": ["counseling", "club"],
    "internship": ["cpt", "work"], "intern": ["cpt", "work"], "job": ["work"], "jobs": ["work"], "employment": ["work"],
    "salary": ["work", "paid"], "graduation": ["opt", "graduate"], "graduating": ["opt"],
    "bus": ["transit"], "shuttle": ["transit"], "train": ["marc", "transit"], "metro": ["transit", "mta"],
    "airport": ["bwi", "airport"], "uber": ["transit", "airport"], "commute": ["transit"],
    "money": ["bank", "fee"], "account": ["bank"], "credit": ["bank"], "debit": ["bank"],
    "cost": ["fee", "tuition"], "price": ["fee"], "pay": ["fee", "bill"], "tuition": ["tuition", "bill"],
    "visa": ["visa"], "embassy": ["visa", "consulate"], "interview": ["visa", "interview"], "stamp": ["visa"],
    "banned": ["travelban"], "ban": ["travelban"], "restricted": ["travelban"], "restriction": ["travelban"],
    "trip": ["travel"], "vacation": ["travel", "break"], "home": ["travel"], "abroad": ["travel"],
    "christmas": ["winter", "break"], "holiday": ["break"], "fly": ["travel", "airport"], "flight": ["travel", "airport"],
    "police": ["police", "safety"], "arrested": ["police", "law"], "detained": ["detain", "ice"], "deport": ["law", "status"],
    "weed": ["cannabis"], "marijuana": ["cannabis"], "alcohol": ["drinking", "alcohol"], "drink": ["drinking"],
    "club": ["organization"], "clubs": ["organization"], "friends": ["organization", "event"],
    "advisor": ["isss", "advisor"], "dso": ["isss", "advisor"], "ambassador": ["ambassador"], "ambassadors": ["ambassador"],
    "office": ["isss"], "isss": ["isss"], "oiss": ["isss"], "cge": ["isss"], "contact": ["contact"],
    "drop": ["enrollment", "credit"], "credits": ["credit", "enrollment"], "class": ["credit", "course"],
    "online": ["online", "course"], "parttime": ["reduced"], "fail": ["enrollment", "status"],
    "extend": ["extension"], "extra": ["extension"], "late": ["late", "arrival"], "defer": ["defer", "late"],
    "snow": ["weather", "winter"], "cold": ["weather", "winter"], "clothes": ["weather", "pack"], "wear": ["weather"],
    "tip": ["tipping"], "tips": ["tipping"], "tax": ["tax"], "taxes": ["tax"], "irs": ["tax"],
    "scam": ["scam"], "fraud": ["scam"], "fake": ["scam"], "wifi": ["tech", "doit"], "password": ["tech", "doit"],
    "calendar": ["calendar"], "semester": ["calendar", "class"], "start": ["calendar", "start"],
    "license": ["license", "mva"], "mva": ["mva"], "car": ["driving", "license"],
    "family": ["family", "visitor"], "parents": ["family", "visitor"], "spouse": ["family", "dependent"],
    "insurance": ["insurance"], "vaccine": ["immunization"], "vaccination": ["immunization"], "shots": ["immunization"],
    "covid": ["immunization"], "tb": ["immunization", "tb"], "luggage": ["pack"], "bring": ["pack"],
    "socialmedia": ["social", "media"], "instagram": ["social", "media"], "facebook": ["social", "media"],
    "pantry": ["essentials", "food"], "homesick": ["counseling", "ambassador"], "mental": ["counseling"],
    "sad": ["counseling"], "fine": ["scam"], "threaten": ["scam"], "arrive": ["arrival", "enter"],
    "arriving": ["arrival", "enter"], "miss": ["late"], "delay": ["late"], "application": ["apply"],
    "medical": ["medical", "health"], "university": ["school"], "college": ["school"], "free": ["free"], "broke": ["essentials"], "hungry": ["essentials", "food"],
}

TOKEN_RE = re.compile(r"[a-z0-9]+")


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.replace("’", "'")


def apply_phrases(text: str) -> str:
    for phrase in sorted(PHRASES, key=len, reverse=True):
        if phrase in text:
            text = re.sub(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", " " + PHRASES[phrase] + " ", text)
    return text


def undouble(t: str) -> str:
    return t[:-1] if len(t) > 3 and t[-1] == t[-2] and t[-1] not in "lsz" and t[-1].isalpha() else t


def stem(t: str) -> str:
    if len(t) > 4 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) > 5 and t.endswith("ing"):
        return undouble(t[:-3])
    if len(t) > 4 and t.endswith("ed"):
        return undouble(t[:-2])
    if len(t) > 5 and t.endswith("ation"):
        return t[:-5]
    if len(t) > 4 and t.endswith("ly"):
        return t[:-2]
    if len(t) > 3 and t.endswith("s") and not t.endswith("ss") and not t.endswith("us"):
        return t[:-1]
    return t


def tokens(text: str) -> list[str]:
    raw = TOKEN_RE.findall(apply_phrases(fold(text)))
    return [stem(t) for t in raw if t not in STOPWORDS and (len(t) > 1 or t.isdigit())]


def synonyms(word: str) -> list[str]:
    return SYNONYMS.get(word) or SYNONYMS.get(stem(word), [])


def query_tokens(text: str, expand: bool = True) -> list[str]:
    raw = TOKEN_RE.findall(apply_phrases(fold(text)))
    out = []
    for t in raw:
        if t in STOPWORDS or not (len(t) > 1 or t.isdigit()):
            continue
        out.append(stem(t))
        if expand:
            out.extend(stem(s) for s in synonyms(t) if stem(s) != stem(t))
    return out


def query_groups(text: str) -> list[set[str]]:
    """One set per distinct query word: the stemmed word plus its stemmed synonyms."""
    raw = TOKEN_RE.findall(apply_phrases(fold(text)))
    groups, seen = [], set()
    for t in raw:
        if t in STOPWORDS or t in seen or not (len(t) > 1 or t.isdigit()):
            continue
        seen.add(t)
        groups.append({stem(t), *(stem(s) for s in synonyms(t))})
    return groups
