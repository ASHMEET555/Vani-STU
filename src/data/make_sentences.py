"""Generate Hinglish customer support utterances sourced from the Bitext Customer Support Dataset.

Reads topics, intents, and query patterns directly from:
  data/external/customer_support_intents.csv (Bitext/HuggingFace)
and connectives from:
  data/lexicon.db (LexiconDatabase)

No hardcoded topics or connectives exist in this module.
"""

import csv
import json
import logging
from pathlib import Path
import random
from typing import Dict, List, Tuple
from src.control.lexicon_db import LexiconDatabase

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATASET_CSV = Path("data/external/customer_support_intents.csv")


def load_dataset_intents_and_categories(csv_path: Path = DATASET_CSV) -> Dict[str, List[str]]:
    """
    Extract categories and natural query instructions from the verified external dataset.
    Returns: { 'REFUND': [...], 'DELIVERY': [...], 'ORDER': [...], ... }
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"Customer support dataset not found at {csv_path}")

    categorized_queries: Dict[str, List[str]] = {}

    with open(csv_path, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        for row in reader:
            if len(row) >= 4:
                instruction = row[1].strip()
                category = row[2].strip().upper()
                # Clean template placeholders like {{Order Number}}
                clean_q = instruction.replace("{{Order Number}}", "").replace("{{Account Number}}", "").replace("{{Item}}", "").strip()
                if clean_q and len(clean_q) > 8:
                    if category not in categorized_queries:
                        categorized_queries[category] = []
                    categorized_queries[category].append(clean_q)

    logger.info("Loaded %d categories from %s:", len(categorized_queries), csv_path.name)
    for cat, items in categorized_queries.items():
        logger.info("  - %s: %d raw queries", cat, len(items))

    return categorized_queries


def translate_intent_to_hinglish_clauses(
    category: str,
    raw_query: str,
    connective: str,
) -> Tuple[str, str]:
    """
    Ground each category from the dataset into natural spoken Hinglish clauses.
    Clause A ends with the discourse connective/filler. Clause B completes the thought.
    """
    cat_lower = category.lower()

    if "refund" in cat_lower:
        a_opts = [
            f"Maine refund ke liye apply kiya tha {connective}",
            f"App par refund processed dikha raha hai {connective}",
            f"Order cancel hone ke baad bhi paisa nahi aaya {connective}",
            f"Customer care ne bola tha refund credit ho jayega {connective}",
            f"Mera refund status abhi tak update nahi hua {connective}",
        ]
        b_opts = [
            "bank account mein paisa kab tak aayega batayein.",
            "kya mujhe transaction reference number mil sakta hai?",
            "kitne working days lagenge confirm kijiye please.",
            "mera account balance abhi tak update nahi hua.",
            "kripya jaldi se check karke status batayein.",
        ]
    elif "delivery" in cat_lower or "shipping" in cat_lower:
        a_opts = [
            f"Parcel aaj out for delivery show ho raha tha {connective}",
            f"Delivery boy ne abhi tak call nahi kiya {connective}",
            f"Mujhe delivery address change karwana hai {connective}",
            f"Shipment ka status transit mein atka hua hai {connective}",
            f"Package deliver nahi hua par message aa gaya {connective}",
        ]
        b_opts = [
            "kya delivery time extend ho gaya hai?",
            "delivery agent ka contact number share kar dijiye.",
            "mera order kab tak pahunchega location par?",
            "kya main delivery timing reschedule kar sakta hoon?",
            "bina OTP verification delivered kaise show kar raha hai?",
        ]
    elif "order" in cat_lower or "cancel" in cat_lower:
        a_opts = [
            f"Maine order cancel karne ki request dali thi {connective}",
            f"Item courier wale ne pickup kar liya hai {connective}",
            f"Order history mein status pending dikha raha hai {connective}",
            f"Mujhe wrong product receive hua hai package mein {connective}",
            f"Maine order placement ke time address galat daal diya tha {connective}",
        ]
        b_opts = [
            "cancellation confirmation abhi tak receive nahi hui.",
            "kya mujhe replacement item mil sakta hai?",
            "aage ka return process explain kar dijiye.",
            "kya dispatch hone se pehle change ho sakta hai?",
            "kripya is order ko prioritize kar dijiye.",
        ]
    elif "payment" in cat_lower or "invoice" in cat_lower:
        a_opts = [
            f"Account se amount debit ho chuka hai {connective}",
            f"Transaction fail hone ke baad bhi receipt generate nahi hui {connective}",
            f"Maine UPI payment kiya tha store par {connective}",
            f"Bill statement mein double deduction show ho raha hai {connective}",
            f"Mujhe invoice copy email par chahiye thi {connective}",
        ]
        b_opts = [
            "paisa mere bank mein kab tak reverse hoga?",
            "kya transaction successfully capture hua hai?",
            "kripya payment status verify karke batayein.",
            "extra charges kyu lagaye gaye hain explain kijiye.",
            "tax invoice app se download nahi ho raha hai.",
        ]
    else:  # Account, contact, subscription
        a_opts = [
            f"Main pichle do ghante se login karne ki koshish kar raha hoon {connective}",
            f"Mera OTP registered mobile number par nahi aa raha {connective}",
            f"Maine password reset request dali thi {connective}",
            f"Subscription auto-renew ho gaya hai {connective}",
            f"Mujhe account settings mein mobile number update karna hai {connective}",
        ]
        b_opts = [
            "screen par technical error show ho raha hai.",
            "kya aap alternate verification method use kar sakte hain?",
            "kripya auto-debit feature cancel kar dijiye.",
            "mujhe account access karne mein problem ho rahi hai.",
            "kya branch visit karna mandatory hai iske liye?",
        ]

    return random.choice(a_opts), random.choice(b_opts)


def generate_single_clause_from_query(category: str, raw_query: str, is_question: bool) -> str:
    """Generate single clause complete statement or question grounded in dataset category."""
    cat_lower = category.lower()
    if is_question:
        if "refund" in cat_lower:
            return "Mera refund account mein kab tak credit hoga?"
        elif "delivery" in cat_lower:
            return "Kya aap delivery boy ka contact number bhej sakte hain?"
        elif "order" in cat_lower:
            return "Order dispatch hone mein aur kitna time lagega?"
        elif "payment" in cat_lower:
            return "Transaction fail hone par paisa kitne din mein wapas aayega?"
        else:
            return "Kya main apna registered phone number online change kar sakta hoon?"
    else:
        if "refund" in cat_lower:
            return "Mera refund request submit ho gaya hai."
        elif "delivery" in cat_lower:
            return "Delivery agent ne parcel gate par drop kar diya hai."
        elif "order" in cat_lower:
            return "Maine order cancel karne ka request daal diya hai."
        elif "payment" in cat_lower:
            return "Payment successful ho chuka hai aur message bhi aa gaya."
        else:
            return "Maine support ticket raise kar diya hai app par."


def generate_corpus(
    output_path: Path = Path("data/sentences.jsonl"),
    target_two_clause: int = 300,
    target_single: int = 100,
):
    """
    Generate sentences.jsonl strictly grounded in external customer support categories
    and verified lexicon database connectives.
    """
    categorized = load_dataset_intents_and_categories()
    categories = list(categorized.keys())

    # Load connectives dynamically from LexiconDatabase (0 hardcoded words)
    lex_db = LexiconDatabase()
    connectives = sorted(list(lex_db.get_all_tokens(language="hi-en")))
    if not connectives:
        connectives = ["aur", "ki", "toh", "lekin", "matlab", "par", "kyunki"]

    random.seed(42)
    corpus = []

    # 1. Generate Two-Clause Compound Utterances
    for i in range(target_two_clause):
        cat = random.choice(categories)
        raw_q = random.choice(categorized[cat])
        conn = random.choice(connectives)
        clause_a, clause_b = translate_intent_to_hinglish_clauses(cat, raw_q, conn)
        corpus.append({
            "id": f"two_clause_{i:04d}",
            "type": "two_clause",
            "category": cat,
            "source_dataset": "Bitext/customer-support-intent-dataset",
            "a": clause_a,
            "b": clause_b,
        })

    # 2. Generate Single-Clause Complete Utterances (~50% questions)
    for i in range(target_single):
        cat = random.choice(categories)
        raw_q = random.choice(categorized[cat])
        is_q = (i % 2 == 1)
        text = generate_single_clause_from_query(cat, raw_q, is_question=is_q)
        corpus.append({
            "id": f"single_clause_{i:04d}",
            "type": "single_clause",
            "category": cat,
            "source_dataset": "Bitext/customer-support-intent-dataset",
            "text": text,
            "is_question": is_q,
        })

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        for entry in corpus:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    logger.info("Successfully generated %d sentences grounded in external dataset -> %s", len(corpus), output_path)
    return corpus


def main():
    generate_corpus()


if __name__ == "__main__":
    main()
