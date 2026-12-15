"""Keyword rules that read a thrift post caption and pull out size, category, price and status."""
import re

# ---------- status ----------
SOLD_PATTERNS = [
    r"\bsold\s*out\b", r"\bsold\b", r"\bclaimed\b", r"\bout of stock\b",
    r"\bnot available\b", r"\bunavailable\b", r"\bbooked\b",
]
HOLD_PATTERNS = [r"\bon hold\b", r"\breserved\b"]
# phrases that contain "sold" but don't mean the item is sold
NOT_SOLD = [
    r"sold\s+as\s+is", r"sold\s+separately", r"items?\s+sold\s+(are|will)", r"once\s+sold",
    r"if\s+sold", r"sold\s+on\s+(a\s+)?first", r"will\s+be\s+sold", r"is\s+sold\s+to\s+the\s+first",
    r"sold\s+items?\s+(won'?t|will\s+not|cannot|can'?t)", r"no\s+returns?.*sold",
]

# ---------- category ----------
CATEGORIES = [
    ("Dresses", r"dress(es)?|gown|maxi|midi dress|sundress|slip dress|bodycon"),
    ("Co-ords", r"co-?ord|matching set|two[- ]piece|2[- ]piece"),
    ("Jumpsuits", r"jumpsuit|romper|playsuit|dungaree|overall"),
    ("Outerwear", r"jacket|blazer|coat|puffer|bomber|windcheater|trench|shacket|waistcoat|vest\b|gilet"),
    ("Knitwear", r"sweater|cardigan|pullover|knit|jumper|sweatshirt|hoodie|turtle ?neck"),
    ("Jeans", r"jeans?|denims?(?! jacket)|levi\'?s|wrangler|\b50[15]s?\b|mom fit|baggy fit|straight fit"),
    ("Skirts", r"skirt|skort"),
    ("Shorts", r"shorts\b"),
    ("Pants", r"pants|trousers?|cargos?|joggers?|leggings|flares?|culottes|palazzo|chinos?|slacks"),
    ("Tops", r"\btops?\b|crop|blouse|shirt|tee\b|t-?shirt|cami|tank|corset|bustier|bodysuit|tube|halter|polo|baby tee"),
    ("Ethnic", r"kurta|kurti|saree|sari|lehenga|salwar|dupatta|anarkali|ethnic"),
    ("Bags", r"\bbags?\b|purse|tote|clutch|handbag|sling|backpack|wallet"),
    ("Shoes", r"shoes?|sneakers?|heels|boots?|sandals?|loafers?|flats|mules|slides"),
    ("Accessories", r"belt|scarf|cap\b|hat\b|sunglasses|jewel|earring|necklace|bracelet|ring\b|hair ?clip|scrunchie|watch"),
]

# ---------- size ----------
LETTER_SIZES = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "XXXL", "2XL", "3XL", "4XL", "FREE"]
LETTER_ALIAS = {"SMALL": "S", "MEDIUM": "M", "LARGE": "L", "EXTRA SMALL": "XS", "EXTRA LARGE": "XL",
                "FREESIZE": "FREE", "FREE SIZE": "FREE", "ONE SIZE": "FREE", "2XL": "XXL", "3XL": "XXXL"}
SIZE_RE = re.compile(
    r"(?:size|sz|fits?|fit\s+till|fits\s+upto|label(?:led)?|tag(?:ged)?)\s*[:\-–=]?\s*"
    r"((?:extra\s+)?(?:xxs|xs|s|m|l|xl|xxl|xxxl|[234]xl|small|medium|large|free\s*size|one\s*size)"
    r"(?:\s*(?:[/\-–]|to|or)\s*(?:xxs|xs|s|m|l|xl|xxl|xxxl|[234]xl|small|medium|large))*)\b",
    re.I,
)
UK_US_RE = re.compile(r"\b(uk|us|eu)\s*[:\-]?\s*(\d{1,2})\b", re.I)
WAIST_RE = re.compile(r"\bwaist\s*(?:size)?\s*[:\-–=]?\s*(\d{2}(?:\.\d)?)\s*(?:\"|”|in(?:ch(?:es)?)?|\b)", re.I)
BUST_RE = re.compile(r"\b(?:bust|chest|pit\s*to\s*pit|p2p)\s*[:\-–=]?\s*(\d{2}(?:\.\d)?)", re.I)
FREE_RE = re.compile(r"\bfree\s*size\b|\bone\s*size\b", re.I)

# ---------- price ----------
PRICE_RES = [
    re.compile(r"(?:₹|rs\.?|inr|price\s*[:\-–=]?\s*(?:₹|rs\.?|inr)?)\s*(\d{2,6}(?:,\d{3})?)", re.I),
    re.compile(r"\b(\d{1,2},\d{3}|\d{2,5})\s*(?:/-|₹|rs\b|inr\b)", re.I),
]
SHIPPING_RE = re.compile(r"(?:shipping|delivery|ship)\s*(?:₹|rs\.?|inr)?\s*\d+", re.I)


def _norm_letter(tok: str) -> str:
    t = re.sub(r"\s+", " ", tok.strip().upper())
    return LETTER_ALIAS.get(t, LETTER_ALIAS.get(t.replace(" ", ""), t))


def find_sizes(text: str) -> list[str]:
    sizes: list[str] = []
    for m in SIZE_RE.finditer(text):
        for part in re.split(r"\s*(?:/|-|–|\bto\b|\bor\b)\s*", m.group(1), flags=re.I):
            s = _norm_letter(part)
            if s in LETTER_SIZES and s not in sizes:
                sizes.append(s)
    if not sizes:  # unlabelled but unambiguous size tokens, e.g. "baby tee XS 399"
        for m in re.finditer(r"(?<![A-Za-z])(XXS|XS|XL|XXL|XXXL)(?![A-Za-z])", text):
            if m.group(1) not in sizes:
                sizes.append(m.group(1))
    if FREE_RE.search(text) and "FREE" not in sizes:
        sizes.append("FREE")
    for m in UK_US_RE.finditer(text):
        s = f"{m.group(1).upper()} {m.group(2)}"
        if s not in sizes:
            sizes.append(s)
    for m in WAIST_RE.finditer(text):
        s = f"W{m.group(1)}"
        if s not in sizes:
            sizes.append(s)
    # a bare "Size 28" means waist for bottoms
    for m in re.finditer(r"\bsize\s*[:\-–=]?\s*(2[4-9]|3[0-9]|4[0-4])\b", text, re.I):
        s = f"W{m.group(1)}"
        if s not in sizes:
            sizes.append(s)
    return sizes


def find_bust(text: str):
    m = BUST_RE.search(text)
    return float(m.group(1)) if m else None


def find_price(text: str):
    cleaned = SHIPPING_RE.sub(" ", text)
    for rx in PRICE_RES:
        for m in rx.finditer(cleaned):
            val = int(m.group(1).replace(",", ""))
            if 50 <= val <= 50000:
                return val
    return None


def find_category(text: str) -> str:
    low = text.lower()
    for name, pat in CATEGORIES:
        if re.search(pat, low):
            return name
    return "Other"


def find_status(text: str) -> str:
    low = text.lower()
    for p in NOT_SOLD:
        low = re.sub(p, " ", low)
    if any(re.search(p, low) for p in SOLD_PATTERNS):
        return "sold"
    if any(re.search(p, low) for p in HOLD_PATTERNS):
        return "hold"
    return "available"


def tag(caption: str) -> dict:
    text = caption or ""
    return {
        "sizes": find_sizes(text),
        "bust": find_bust(text),
        "price": find_price(text),
        "category": find_category(text),
        "status": find_status(text),
    }
