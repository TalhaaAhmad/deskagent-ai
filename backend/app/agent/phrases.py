"""The app's own words after a tap, and what the AI did, in the customer's language. The AI writes everything else."""

import re

ENGLISH = set("the is my i need want please can you not for and what when how much do does have it to of a an your".split())
ROMAN_URDU = set(
    "hai hain ho karna karni karwani karwana karein kar chahiye nahi mera meri mere ka ki ke ko se mein aur kya kab "
    "kitne kitna kitni raha rahi wala bhi do dein aap mujhe theek".split()
)


def language(said: list[str]) -> str:
    """ur (Urdu script), en, or roman. The newest message that shows it decides."""
    for text in reversed(said):
        if re.search(r"[\u0600-\u06ff]", text):
            return "ur"
        words = re.findall(r"[a-z]+", text.lower())
        english, roman = (sum(word in known for word in words) for known in (ENGLISH, ROMAN_URDU))
        if english or roman:
            return "en" if english > roman else "roman"
    return "roman"


YES = set("haan han haa ji jee yes yeah yep ok okay theek thik sahi bilkul done sure confirm perfect correct right ہاں جی ٹھیک اوکے بلکل بالکل صحیح".split())
WITH_YES = set(
    "hai he h kar karo dein do den karein please plz shukriya thanks thank you booking book it sab sub all is that s "
    "ہے کر دیں شکریہ سب".split()
)
LONGEST_YES = 6  # words


def is_yes(text: str) -> bool:
    """A clear yes and nothing else, such as "Ji theek hai, book kar dein". With any other word the AI reads it."""
    if "?" in text or "؟" in text:
        return False
    words = re.findall(r"[^\W\d_]+|\d+", text.lower())
    return 0 < len(words) <= LONGEST_YES and any(word in YES for word in words) and set(words) <= YES | WITH_YES


SAY = {
    "roman": {
        "address": "Theek hai. Technician kahan aaye?",
        "delivery": "Kahan bhejein?",
        "time": "Kis waqt aayein?",
        "taken": "Ye waqt abhi kisi aur ne le liya. Dusra chun lein.",
        "elsewhere": "Aap ke area mein ye waqt khali nahi. In mein se chun lein.",
        "details": "Apna naam, number aur pata dekh lein. Sab sahi hai?",
        "check": "Ek nazar dekh lein. Confirm karne tak kuch book nahi hoga.",
        "kept": "Theek hai. {number} waise hi pakki hai.",
        "services": "Kaunsa kaam hai?",
        "products": "Ye parts abhi mil jayenge. Kitne chahiye?",
    },
    "en": {
        "address": "Good. Where should the technician come?",
        "delivery": "Where should we send it?",
        "time": "What time suits you?",
        "taken": "Someone just took that time. Please choose another one.",
        "elsewhere": "That time isn't free in your area. Please choose one of these.",
        "details": "Please check your name, number and address. Is everything right?",
        "check": "Please check it. Nothing is booked until you confirm.",
        "kept": "All right. {number} stays as it was.",
        "services": "What do you need?",
        "products": "These parts are in stock. How many do you need?",
    },
    "ur": {
        "address": "ٹھیک ہے۔ ٹیکنیشن کہاں آئے؟",
        "delivery": "کہاں بھیجیں؟",
        "time": "کس وقت آئیں؟",
        "taken": "یہ وقت ابھی کسی اور نے لے لیا۔ دوسرا چن لیں۔",
        "elsewhere": "آپ کے علاقے میں یہ وقت خالی نہیں۔ ان میں سے چن لیں۔",
        "details": "اپنا نام، نمبر اور پتہ دیکھ لیں۔ سب صحیح ہے؟",
        "check": "ایک نظر دیکھ لیں۔ کنفرم کرنے تک کچھ بک نہیں ہوگا۔",
        "kept": "ٹھیک ہے۔ {number} ویسے ہی پکی ہے۔",
        "services": "کون سا کام ہے؟",
        "products": "یہ پارٹس ابھی مل جائیں گے۔ کتنے چاہئیں؟",
    },
}

DONE = {
    "roman": {
        "create_draft": "Request note ki",
        "free_times": "Khali waqt dekhe",
        "quote": "Qeemat nikali",
        "search_help": "Guide mein dekha",
        "find_requests": "Booking dekhi",
        "propose_change": "Tabdeeli tayyar ki",
        "hand_to_person": "Team ko bata diya",
        "total": "Total nikala",
        "stock": "Stock dekha",
    },
    "en": {
        "create_draft": "Noted your request",
        "free_times": "Checked the free times",
        "quote": "Worked out the price",
        "search_help": "Looked in the guide",
        "find_requests": "Looked up your booking",
        "propose_change": "Prepared the change",
        "hand_to_person": "Told the team",
        "total": "Worked out the total",
        "stock": "Checked the stock",
    },
    "ur": {
        "create_draft": "درخواست نوٹ کی",
        "free_times": "خالی وقت دیکھے",
        "quote": "قیمت نکالی",
        "search_help": "گائیڈ میں دیکھا",
        "find_requests": "بکنگ دیکھی",
        "propose_change": "تبدیلی تیار کی",
        "hand_to_person": "ٹیم کو بتا دیا",
        "total": "ٹوٹل نکالا",
        "stock": "اسٹاک دیکھا",
    },
}


def work_done(tongue: str, logs: list) -> str | None:
    """What the AI really did for this answer, such as "Booking dekhi, khali waqt dekhe". Only what worked."""
    did = []
    for log in logs:
        if not log.result.get("ok"):
            continue
        data = log.result.get("data")
        times = log.tool == "check_slots" or (isinstance(data, dict) and "free_times" in data)
        did.append("free_times" if times else log.tool)
    words = [DONE[tongue][name] for name in dict.fromkeys(did)]
    if len(words) > 1:
        words = [word for name, word in zip(dict.fromkeys(did), words) if name != "create_draft"] or words
    return ", ".join([words[0], *(word[0].lower() + word[1:] for word in words[1:])]) if words else None
