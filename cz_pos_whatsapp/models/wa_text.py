# -*- coding: utf-8 -*-
"""Kakao Hattı ✦ — pure Turkish text helpers (no Odoo import).

Everything here is plain Python (re, difflib, unicodedata) so it can be unit
tested without a database:

* normalisation (Turkish-locale lowercase, accent folding);
* conversation tags (Sipariş, Adres, Ödeme, Durum, Şikayet, Soru, Rezervasyon);
* closers ("teşekkürler", "tamam", a lone emoji) that never start a timer;
* the order parser behind "Sepete Dök" (segments, quantities, pack sizes,
  modifiers, address and payment lines) and the fuzzy product matcher;
* the thread state machine ("waiting for us" or answered), shared by the live
  hook and the install backfill.
"""
import difflib
import re
import unicodedata

# --------------------------------------------------------------------------- normalisation
_TR_UPPER = {"I": "ı", "İ": "i"}
_APOSTROPHES = "'’‘`´ʼ"


def tr_lower(text):
    """Turkish-locale lowercase: I → ı, İ → i (Python's lower() gets both wrong)."""
    if not text:
        return ""
    return "".join(_TR_UPPER.get(c, c) for c in str(text)).lower()


def fold(text):
    """tr_lower + ç ğ ı ö ş ü (and â î û) folded to ASCII. Punctuation is kept."""
    t = tr_lower(text).replace("ı", "i")
    t = unicodedata.normalize("NFKD", t)
    return "".join(c for c in t if not unicodedata.combining(c))


def norm(text):
    """fold + apostrophes split ("11'li" → "11 li") + punctuation removed + spaces collapsed."""
    t = fold(text)
    for a in _APOSTROPHES:
        t = t.replace(a, " ")
    t = t.replace("×", " x ")
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def tokens(text):
    return norm(text).split()


# --------------------------------------------------------------------------- tags
TAG_WEIGHTS = {
    "sikayet": 2.0,
    "durum": 1.6,
    "siparis": 1.5,
    "adres": 1.4,
    "odeme": 1.3,
    "rezervasyon": 1.0,
    "soru": 1.0,
}
TAG_LABELS = {
    "sikayet": "Şikayet",
    "durum": "Durum",
    "siparis": "Sipariş",
    "adres": "Adres",
    "odeme": "Ödeme",
    "rezervasyon": "Rezervasyon",
    "soru": "Soru",
}

_RX = {
    "siparis": re.compile(
        r"\b(tane|adet|porsiyon|siparis\w*|gonder\w*|istiyorum|isterim|istiyoruz|"
        r"\d+\s*(li|lu|lik|luk)\b|\d+(li|lu)\b|x\s?\d+\b|\d+\s?x\b)"),
    "adres": re.compile(
        r"(\bmah\b|\bmahalle\w*|\bsok\b|\bsokak\w*|\bsk\b|\bcad\b|\bcadde\w*|\bblok\w*|\bdaire\w*|"
        r"\bkat\b|\bno\s*[:.]?\s*\d|\bapt\b|\bapartman\w*|\bsitesi?\b|\badres\w*|"
        r"\b[a-wyz]\d{1,2}\s+(blok\s+)?\d{1,4}\b|\b\d{1,4}\s*/\s*\d{1,4}\b)"),
    "odeme": re.compile(r"(\bkart\w*|\bkredi\w*|\bnakit\w*|\bhavale\w*|\beft\b|\biban\b|\bkapida\b|\btemassiz\b)"),
    "durum": re.compile(
        r"(yola cik\w*|\bnerde\b|\bnerede\b|ne zaman gel\w*|ne zaman ulas\w*|kac (dk|dakika)|hazir mi\b|"
        r"geliyor mu|cikti mi|yolda mi|ne durumda|ne oldu)"),
    # "soğuk" alone is a normal modifier ("soğuk kahve"): only the complaint forms count.
    "sikayet": re.compile(
        r"(\bhala\b|gelmedi|bekliyorum|bekliyoruz|kurye bekliyor|arayabilir misiniz|arar misiniz|"
        r"soguk geldi|soguktu|sogumus|yanlis|eksik|rezalet|berbat|iptal)"),
    "soru": re.compile(r"(\?|fiyat\w*|\bmenu\w*|var mi\b|\bkacta\b|acik mi\b|ne kadar|kac (tl|lira))"),
    "rezervasyon": re.compile(r"(rezervasyon\w*|\bmasa\b|\bmasaya\b|kisilik|yer ayir\w*)"),
}


def classify(text):
    """Tags of a message, strongest first (several are allowed)."""
    f = fold(text)
    for a in _APOSTROPHES:
        f = f.replace(a, " ")
    found = [tag for tag, rx in _RX.items() if rx.search(f)]
    return sorted(found, key=lambda t: -TAG_WEIGHTS[t])


def primary_tag(tags):
    tags = [t for t in (tags or []) if t in TAG_WEIGHTS]
    return max(tags, key=lambda t: TAG_WEIGHTS[t]) if tags else False


# --------------------------------------------------------------------------- closers & greetings
_CLOSER_CORE = {
    "tesekkurler", "tesekkurlerr", "tesekkur", "tesekkurle", "tsk", "tskler", "tesekuler",
    "sagolun", "sagol", "saolun", "saol", "sag", "tamam", "tamamdir", "tmm", "tm", "ok", "okey",
    "okay", "peki", "eyvallah", "anladim", "olur", "super", "harika", "mukemmel", "eline", "elinize",
}
_CLOSER_EXTRA = {
    "ederim", "ederiz", "olun", "cok", "iyi", "aksamlar", "gunler", "calismalar", "kolay", "gelsin",
    "guzel", "abi", "abla", "hocam", "rica", "afiyet", "olsun", "size", "de", "da", "sizlere", "saglik",
    "hayirli", "isler", "aksam", "gun", "geceler",
}
GREETING_WORDS = {
    "merhaba", "merhabalar", "mrb", "mrhb", "selam", "selamlar", "slm", "selamun", "aleykum",
    "kolay", "gelsin", "iyi", "aksamlar", "gunler", "gunaydin", "hayirli", "isler", "calismalar",
    "hosgeldiniz", "abi", "abla", "hocam", "sayin", "efendim", "hanim", "bey",
}


def is_closer(text):
    """A message that needs no answer: thanks, ok, a lone emoji or sticker."""
    if text is None:
        return False
    raw = str(text).strip()
    if not raw:
        return False
    if not re.search(r"[0-9A-Za-zÀ-ɏ]", raw):
        # emoji / punctuation only — but a lone "?" is a question
        return "?" not in raw
    if "?" in raw:
        return False
    toks = tokens(raw)
    if not toks:
        return True
    return all(t in _CLOSER_CORE or t in _CLOSER_EXTRA for t in toks) and any(t in _CLOSER_CORE for t in toks)


def is_greeting_only(text):
    toks = tokens(text)
    return bool(toks) and all(t in GREETING_WORDS for t in toks)


# --------------------------------------------------------------------------- payment & address
PAYMENT_LABELS = {"nakit": "Nakit", "kart": "Kapıda kart", "havale": "Havale/EFT"}
_PAY_RX = [
    ("kart", re.compile(r"(\bkart\w*|\bkredi\w*|\bpos\b|\btemassiz\b)")),
    ("nakit", re.compile(r"(\bnakit\w*|\bcash\b|\bpesin\w*)")),
    ("havale", re.compile(r"(\bhavale\w*|\beft\b|\biban\b)")),
]


def detect_payment(text):
    """'nakit' | 'kart' | 'havale', or None when absent or ambiguous ("havale ya da nakit?")."""
    f = norm(text)
    found = {key for key, rx in _PAY_RX if rx.search(f)}
    return found.pop() if len(found) == 1 else None


# --------------------------------------------------------------------------- order parsing
NUMBER_WORDS = {
    "bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8,
    "dokuz": 9, "on": 10, "yarim": 0.5, "bi": 1, "birer": 1, "ikiser": 2,
}
QTY_UNITS = {"tane", "adet", "porsiyon", "porsiyonluk", "tanesi", "taneden", "adedi"}
SIZE_SUFFIX = {"li", "lu", "lik", "luk"}
SEPARATORS_RX = re.compile(r"\s*(?:[,;+]|\s(?:ve|bir de|birde|bi de|bide|ayrica|ayrıca)\s)\s*", re.IGNORECASE)
MOD_WORDS = {
    "bol", "az", "ekstra", "extra", "duble", "double", "buyuk", "kucuk", "sicak", "soguk", "buzlu",
    "yaninda", "sade", "orta", "sekerli", "light", "ilik",
}
ADDON_WORDS = {
    "sos", "sosu", "soslu", "seker", "sut", "buz", "krema", "kaymak", "bal", "cikolata", "peynir",
    "tereyag", "findik", "karamel", "kopuk", "shot", "espresso", "tarcin", "limon", "nane",
}
STOP_WORDS = GREETING_WORDS | {
    "gonder", "gonderin", "gonderir", "gonderirmisiniz", "gonderebilir", "gonderebilirmisiniz", "gondermek",
    "misiniz", "misin", "mi", "mu", "musunuz", "istiyorum", "isterim", "istiyoruz", "istiyoz", "alabilir",
    "alabilirmiyim", "miyim", "alayim", "alalim", "alicam", "alacagim", "olsun", "olabilir", "de", "da",
    "ve", "ile", "icin", "bana", "bize", "siparis", "siparisi", "siparisim", "vermek", "verecegim",
    "vericem", "ekle", "ekleyin", "ekler", "lutfen", "rica", "ederim", "sey", "birde", "ayrica", "bide",
    "yapar", "yaparmisiniz", "yollar", "yollayin", "getir", "getirin", "getirir", "paket", "eve",
    "adet", "tane", "porsiyon", "tanesi", "cok", "tesekkurler", "tesekkur", "sagolun", "su an", "simdi",
    "hemen", "acil", "bi", "bu", "su", "o", "la", "ya", "ama", "fakat", "yalniz", "sadece",
}
# "su" is water; keep it as a product word when it stands alone (handled in parse_segment).
_KEEP_ALONE = {"su"}

# Turkish words guests write → English words of the POS product names (folded).
TR_EN = {
    "cikolata": "chocolate", "cikolatali": "chocolate", "kruvasan": "croissant", "kruasan": "croissant",
    "kruvasn": "croissant", "sufle": "souffle", "vafel": "waffle", "wafel": "waffle", "vaffle": "waffle",
    "krep": "crepe", "dondurma": "ice cream", "dondurmali": "ice cream", "kahve": "coffee",
    "kahvesi": "coffee", "turk": "turkish", "cay": "tea", "su": "water", "limonata": "lemonade",
    "portakal": "orange", "suyu": "juice", "meyve": "fruit", "meyveli": "fruit", "cilek": "strawberry",
    "cilekli": "strawberry", "muz": "banana", "muzlu": "banana", "findik": "hazelnut",
    "findikli": "hazelnut", "fistik": "pistachio", "fistikli": "pistachio", "beyaz": "white",
    "sutlu": "milk", "bitter": "dark", "karamel": "caramel", "karamelli": "caramel", "tost": "toast",
    "omlet": "omelette", "yumurta": "egg", "peynir": "cheese", "peynirli": "cheese",
    "kahvalti": "breakfast", "kahvaltisi": "breakfast", "tabagi": "plate", "tabak": "plate",
    "pankek": "pancake", "salata": "salad", "makarna": "pasta", "sandvic": "sandwich", "kek": "cake",
    "pasta": "cake", "kurabiye": "cookie", "buzlu": "iced", "soguk": "cold", "sicak": "hot",
    "nar": "pomegranate", "elma": "apple", "limon": "lemon", "nane": "mint", "tatli": "dessert",
    "kase": "bowl", "kutu": "box", "kutusu": "box", "hediye": "gift", "rulo": "roll", "rol": "roll",
    "fondu": "fondue", "kakao": "cocoa", "moka": "mocha", "amerikano": "americano",
    "espiresso": "espresso", "filtre": "filter", "sahlep": "salep", "brovni": "brownie",
    "sut": "milk", "bal": "honey", "kaymak": "cream", "patates": "potato", "kizartmasi": "fries",
    "tavuk": "chicken", "et": "meat", "kofte": "meatball", "sicakcikolata": "hot chocolate",
}

_SUFFIXES = ("lari", "leri", "lar", "ler", "si", "su", "yi", "yu", "ya", "ye", "li", "lu", "i", "u", "a", "e")


def strip_suffix(tok, vocab=()):
    """Light Turkish suffix stripping, only when the stem is a known word (avoids latte → latt)."""
    if tok in vocab or tok in TR_EN or len(tok) < 4:
        return tok
    for suf in _SUFFIXES:
        if tok.endswith(suf) and len(tok) - len(suf) >= 3:
            stem = tok[: -len(suf)]
            if stem in vocab or stem in TR_EN:
                return stem
    return tok


def translate_tokens(toks, vocab=()):
    out = []
    keys = list(TR_EN)
    for t in toks:
        if t in vocab:
            out.append(t)
            continue
        s = strip_suffix(t, vocab)
        if s in TR_EN:
            out.extend(TR_EN[s].split())
        elif s in vocab:
            out.append(s)
        elif len(s) >= 4:
            close = difflib.get_close_matches(s, keys, n=1, cutoff=0.82)
            out.extend(TR_EN[close[0]].split() if close else [s])
        else:
            out.append(s)
    return out


def _qty_of(tok, nxt):
    """Quantity in a token (and whether the next token is consumed), or (None, False)."""
    if nxt in SIZE_SUFFIX:
        return None, False
    m = re.fullmatch(r"(\d{1,2})x|x(\d{1,2})", tok)
    if m:
        return float(m.group(1) or m.group(2)), False
    if tok.isdigit():
        n = int(tok)
        if 1 <= n <= 50:
            return float(n), nxt in QTY_UNITS or nxt == "x"
        return None, False
    if tok in NUMBER_WORDS:
        # "bir" is also the article ("bir latte"): quantity 1 either way.
        return float(NUMBER_WORDS[tok]), nxt in QTY_UNITS
    return None, False


def _new_item():
    return {"qty": None, "size": None, "mods": [], "words": [], "raw": ""}


def split_segments(text):
    """Lines → segments on newline , ; + 've' 'bir de' … (guests split one order across words)."""
    out = []
    for line in re.split(r"[\r\n]+", str(text or "")):
        for seg in SEPARATORS_RX.split(" %s " % line):
            seg = seg.strip(" .!")
            if seg:
                out.append(seg)
    return out


def parse_segment(seg):
    """One segment → one or more raw items {qty, size, mods, words, raw}."""
    toks = tokens(seg)
    items, cur = [], _new_item()
    i = 0
    while i < len(toks):
        t = toks[i]
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        # pack size: "11 li", "11li", "6'lı" (never a quantity)
        m = re.fullmatch(r"(\d{1,3})(li|lu|lik|luk)", t)
        if m or (t.isdigit() and nxt in SIZE_SUFFIX):
            cur["size"] = "%s li" % (m.group(1) if m else t)
            i += 1 if m else 2
            continue
        if t in ("x", "×") and nxt.isdigit() and cur["words"] and cur["qty"] is None:
            cur["qty"] = float(nxt) if 1 <= int(nxt) <= 50 else None
            i += 2
            continue
        mx = re.fullmatch(r"x(\d{1,2})", t)
        if mx and cur["words"] and cur["qty"] is None:
            cur["qty"] = float(mx.group(1))  # "latte x3": the quantity comes after the product
            i += 1
            continue
        q, consume = _qty_of(t, nxt)
        if q is not None:
            if cur["words"] or cur["size"]:
                items.append(cur)
                cur = _new_item()
            if cur["qty"] is None:
                cur["qty"] = q
            i += 2 if consume else 1
            continue
        if len(t) > 4 and (t.endswith("siz") or t.endswith("suz")):
            cur["mods"].append(t)
            i += 1
            continue
        if t in MOD_WORDS:
            if nxt in ADDON_WORDS:
                cur["mods"].append("%s %s" % (t, nxt))
                i += 2
            else:
                cur["mods"].append(t)
                i += 1
            continue
        if t in STOP_WORDS and not (t in _KEEP_ALONE and not cur["words"] and (not nxt or nxt in STOP_WORDS)):
            i += 1
            continue
        cur["words"].append(t)
        i += 1
    items.append(cur)
    items = [it for it in items if it["qty"] is not None or it["size"] or it["words"] or it["mods"]]
    for it in items:
        it["raw"] = seg
    return items


def item_key(item):
    """Dictionary key of an item: its product words plus the pack size ("kruvasan", "11 li")."""
    parts = list(item.get("words") or [])
    if item.get("size"):
        parts.append(item["size"].replace(" ", ""))
    return " ".join(parts)


def alias_key(text):
    """Normalised dictionary key: "11'li" and "11 li" → "11li"."""
    return re.sub(r"\b(\d+) (li|lu|lik|luk)\b", r"\1\2", norm(text))


def analyse(text):
    """Split guest text into product items, address, payment and leftover notes (no matching yet)."""
    out = {"items": [], "address": [], "payment": None, "notes": [], "ignored": []}
    payments = set()
    for seg in split_segments(text):
        tags = set(classify(seg))
        if is_greeting_only(seg) or is_closer(seg):
            out["ignored"].append(seg)
            continue
        raw_items = parse_segment(seg)
        has_qty = any(it["qty"] is not None or it["size"] for it in raw_items)
        if "odeme" in tags and not has_qty:
            p = detect_payment(seg)
            if p:
                payments.add(p)
            else:
                out["notes"].append(seg)
            continue
        if "adres" in tags and not ("siparis" in tags and has_qty):
            out["address"].append(seg)
            continue
        if tags & {"soru", "durum", "sikayet", "rezervasyon"} and not has_qty:
            out["ignored"].append(seg)
            continue
        for it in raw_items:
            if not it["words"] and not it["size"] and it["mods"]:
                # "şekersiz" on its own line belongs to the item before it
                if out["items"]:
                    out["items"][-1]["mods"].extend(it["mods"])
                else:
                    out["notes"].append(seg)
                continue
            out["items"].append(it)
    out["payment"] = payments.pop() if len(payments) == 1 else None
    out["address"] = ", ".join(out["address"])
    return out


# --------------------------------------------------------------------------- matching
BAND_GREEN = 0.85
BAND_CHECK = 0.6


def _trigrams(s):
    s = "  %s " % s
    return {s[i:i + 3] for i in range(len(s) - 2)}


def _soft_jaccard(a, b):
    if not a or not b:
        return 0.0
    hit = 0.0
    used = set()
    for t in a:
        best, best_j = 0.0, None
        for j, u in enumerate(b):
            if j in used:
                continue
            r = 1.0 if t == u else (difflib.SequenceMatcher(None, t, u).ratio() if abs(len(t) - len(u)) <= 3 else 0.0)
            if r > best:
                best, best_j = r, j
        if best >= 0.8:
            hit += best
            used.add(best_j)
    return hit / (len(a) + len(b) - hit)


def similarity(query_tokens, name_tokens):
    """max(soft token Jaccard, difflib ratio, trigram Jaccard) between two token lists."""
    if not query_tokens or not name_tokens:
        return 0.0
    qa, na = " ".join(query_tokens), " ".join(name_tokens)
    if qa == na:
        return 1.0
    jac = _soft_jaccard(query_tokens, name_tokens)
    seq = difflib.SequenceMatcher(None, qa, na).ratio()
    ta, tb = _trigrams(qa), _trigrams(na)
    tri = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
    return max(jac, seq, tri)


def band(score):
    return "green" if score >= BAND_GREEN else ("check" if score >= BAND_CHECK else "grey")


class ProductIndex:
    """Products of one POS (names in every language available) plus the branch dictionary.

    products: iterable of {"id": int, "names": [str, ...]}
    aliases:  iterable of {"key": str, "product_id": int, "confirmed": bool}
    """

    def __init__(self, products, aliases=()):
        self.entries = []
        self.vocab = set()
        for p in products:
            seen = set()
            for name in p.get("names") or []:
                toks = tokens(name)
                key = " ".join(toks)
                if not toks or key in seen:
                    continue
                seen.add(key)
                self.entries.append((p["id"], toks))
                self.vocab.update(toks)
        self.alias = {}
        for a in aliases:
            key = alias_key(a.get("key"))
            if key:
                prev = self.alias.get(key)
                if not prev or (a.get("confirmed") and not prev[1]):
                    self.alias[key] = (a["product_id"], bool(a.get("confirmed")))

    def _variants(self, words, mods):
        """Query forms: as written, suffix-stripped, translated; and translated with the modifiers."""
        core = list(words)
        stripped = [strip_suffix(t, self.vocab) for t in core]
        mod_toks = [t for m in mods for t in m.split()]
        return {"core": [core, stripped, translate_tokens(core, self.vocab)],
                "full": translate_tokens(mod_toks + core, self.vocab)}

    def match(self, item, limit=3):
        """[(product_id, score, via)] best first; via ∈ alias, name, size."""
        key = item_key(item)
        scores = {}

        def put(pid, score, via):
            if score > scores.get(pid, (0, ""))[0]:
                scores[pid] = (score, via)

        if key and alias_key(key) in self.alias:
            pid, confirmed = self.alias[alias_key(key)]
            put(pid, 1.0 if confirmed else 0.84, "alias")
        words, mods = item.get("words") or [], item.get("mods") or []
        if words:
            groups = self._variants(words, mods)
            full = groups["full"]
            for pid, name_toks in self.entries:
                core_score = max(similarity(v, name_toks) for v in groups["core"] if v)
                full_score = similarity(full, name_toks) if full and mods else 0.0
                put(pid, max(full_score, core_score - 0.02 if mods else core_score), "name")
            # confirmed dictionary entries also help near spellings ("kruvasn")
            for akey, (pid, confirmed) in self.alias.items():
                if confirmed:
                    put(pid, similarity(tokens(key), akey.split()) * 0.95, "alias")
        if item.get("size") and not words:
            n = item["size"].split()[0]
            for pid, name_toks in self.entries:
                if n in name_toks or ("%sli" % n) in name_toks or ("%slu" % n) in name_toks:
                    put(pid, 0.7, "size")  # mustard at best: a pack size is never guessed green
        ranked = sorted(scores.items(), key=lambda kv: -kv[1][0])[:limit]
        return [(pid, round(sc, 3), via) for pid, (sc, via) in ranked]


def parse_order(text, index):
    """Guest text → draft cart: lines (with candidates and bands), address, payment, notes."""
    data = analyse(text)
    lines = []
    for it in data["items"]:
        cands = index.match(it) if index else []
        top = cands[0][1] if cands else 0.0
        has_qty = it["qty"] is not None or bool(it["size"])
        if not has_qty and top < BAND_CHECK:
            data["notes"].append(it["raw"])  # free text without a quantity and no product: just a note
            continue
        # modifiers already part of the chosen product name ("buzlu" in "Iced Latte") are not repeated
        mods = list(it["mods"])
        lines.append({
            "key": item_key(it),
            "raw": it["raw"],
            "qty": it["qty"] if it["qty"] is not None else 1.0,
            "size": it["size"],
            "mods": mods,
            "candidates": [{"product_id": pid, "score": sc, "via": via} for pid, sc, via in cands],
            "band": band(top) if cands else "grey",
        })
    return {"lines": lines, "address": data["address"], "payment": data["payment"],
            "notes": data["notes"], "ignored": data["ignored"]}


# --------------------------------------------------------------------------- thread state
def new_state():
    return {
        "unanswered": False, "wait_since": False, "tags": [], "preview": "", "last_in_at": False,
        "last_in_msg_id": 0, "last_out_at": False, "last_out_kind": False, "last_out_label": False,
        "last_activity_at": False, "last_msg_id": 0, "hold_until": False, "hold_used": False,
        "reply_delay_sec": 0, "reopened": False,
    }


def fold_thread_state(state, msg):
    """Apply one message to the thread state ("waiting for us" rule of DESIGN 2.2).

    msg: {"id", "date" (naive UTC datetime), "dir": "in"|"out", "text", "has_media",
          "kind": guest|pos|phone|auto|odoo, "label"}
    Returns the new state (the input is not modified). Messages at or below
    state["last_msg_id"] are ignored, so the function is idempotent.
    """
    st = dict(state)
    if msg["id"] <= (st.get("last_msg_id") or 0):
        return st
    st["last_msg_id"] = msg["id"]
    st["last_activity_at"] = msg["date"]
    text = (msg.get("text") or "").strip()
    st["reopened"] = False
    if msg["dir"] == "in":
        st["last_in_at"] = msg["date"]
        st["last_in_msg_id"] = msg["id"]
        st["preview"] = (text or msg.get("media_label") or "")[:160]
        closer = is_closer(text) if text else (msg.get("media_kind") == "sticker")
        if closer:
            st["unanswered"] = False
            st["wait_since"] = False
            st["hold_until"] = False
            return st
        msg_tags = classify(text) if text else []
        if not st.get("unanswered"):
            st["unanswered"] = True
            st["wait_since"] = msg["date"]
            st["tags"] = msg_tags
            st["hold_used"] = False
            st["reply_delay_sec"] = 0
            st["reopened"] = True
        else:
            st["tags"] = sorted(set(st.get("tags") or []) | set(msg_tags), key=lambda t: -TAG_WEIGHTS[t])
        return st
    # ours: POS, phone echo, automatic or Discuss
    if st.get("unanswered") and st.get("wait_since") and not st.get("reply_delay_sec"):
        try:
            st["reply_delay_sec"] = int((msg["date"] - st["wait_since"]).total_seconds())
        except Exception:  # noqa: BLE001
            pass
    st["unanswered"] = False
    st["wait_since"] = False
    st["hold_until"] = False
    st["last_out_at"] = msg["date"]
    st["last_out_kind"] = msg.get("kind") or "odoo"
    st["last_out_label"] = msg.get("label") or False
    if not st.get("preview"):
        st["preview"] = text[:160]
    return st


def unresolved_placeholders(text):
    """{ad}, {süre}… left in a quick reply the cashier did not fill in."""
    return re.findall(r"\{[^{}\s]{1,20}\}", text or "")
