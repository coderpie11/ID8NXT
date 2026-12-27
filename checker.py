"""Conservative, sentence-level checks for short English support policies."""

import re
from decimal import Decimal

VERDICTS = ("SUPPORTED", "UNSUPPORTED", "CONTRADICTED", "OFF_TOPIC")
CONDITION = re.compile(r"\b(if|unless|when|only|with|after|before|except|provided|requires?)\b", re.I)
# Split coordinated clauses only when a fresh subject and verb are apparent.
VERB = r"\b(?:is|are|can|must|will|may|takes?|costs?|includes?|requires?)\b"
JOIN = re.compile(r",?\s+(?:and|but)\s+(?=(?:[\w'-]+\s+){1,5}" + VERB + ")", re.I)
STOP = set("a an the is are was were be do does can will may must not no never "
           "for to in on of with from and or by within if only it you your we our "
           "they this that take takes business day days hours weeks".split())
RELATED = set("order orders customer customers product products return returns refund refunds "
              "exchange exchanges shipping delivery replacement replacements warranty".split())


def split_claims(text):
    claims = []
    for sentence in re.split(r"[;!\n]+|(?<=\?)|\.(?!\d)", text):
        sentence = sentence.strip(" \t\r•")
        if sentence:
            # Splitting a condition away from its scope can change the meaning.
            parts = JOIN.split(sentence)
            if sentence.endswith("?") or CONDITION.search(sentence):
                claims.append(sentence)
            elif all(re.search(VERB, p, re.I) for p in parts):
                claims.extend(parts)
            else:
                claims.append(sentence)
    return claims


def normalize(text):
    text = " ".join(text.casefold().replace("’", "'").split())
    text = re.sub(r"\b(can't|cannot)\b", "can not", text)
    text = re.sub(r"\b(is|are|do|does)n't\b", r"\1 not", text)
    text = re.sub(r"\brefunds are not processed in\b", "refunds do not take", text)
    text = re.sub(r"\brefunds are processed in\b", "refunds take", text)
    text = re.sub(r"\bproducts can be returned\b", "customers can return products", text)
    return text


def keywords(text):
    return set(re.findall(r"[^\W\d_]+", text)) - STOP


def positive_form(text):
    # Recognize a single, local polarity change. Keep condition polarity intact.
    if " do not " in text:
        return text.replace(" do not ", " ", 1)
    return re.sub(r"\b(is|are|can|will) not ", r"\1 ", text, count=1)


def conflict(left, right):
    if CONDITION.search(left + " " + right):
        return None
    if positive_form(left) == right or positive_form(right) == left:
        return "The policy says the opposite about this action."

    # Only single-valued predicates, with the same subject and unit.
    if re.search(r"\b(not|never|may|can|might|sometimes|usually)\b", left + " " + right):
        return None
    a, b = quantity(left), quantity(right)
    if a and b:
        claim_key, claim_value, claim_amount = a
        policy_key, policy_value, policy_amount = b
        if claim_key == policy_key and claim_value != policy_value:
            return f"The policy specifies {policy_amount}, while the claim says {claim_amount}."
    return None


def quantity(text):
    """Return the comparison key, exact numeric value and original amount."""
    duration = re.fullmatch(
        r"(.+ takes?) (\d+(?:\.\d+)?) ((?:business |calendar )?(?:days?|hours?|weeks?|months?))", text
    )
    if duration:
        subject, value, unit = duration.groups()
        return (subject, unit.rstrip("s")), Decimal(value), f"{value} {unit}"
    price = re.fullmatch(r"(.+ costs?) \$(\d+(?:\.\d+)?)", text)
    if price:
        subject, value = price.groups()
        return (subject, "$"), Decimal(value), "$" + value
    return None


def judge(claim, policy):
    if claim.endswith("?"):
        return "UNSUPPORTED", "", "A question makes no factual assertion."
    target = normalize(claim)
    terms = keywords(target)
    matches, conflicts = [], []
    best, score = "", 0
    for source, fact, words in policy:
        overlap = len(terms & words)
        if overlap > score:
            best, score = source, overlap
        if target == fact:
            matches.append(source)
        elif reason := conflict(target, fact):
            conflicts.append((source, reason))

    if matches and conflicts:
        return "UNSUPPORTED", matches[0] + " / " + conflicts[0][0], "Policy statements disagree. Review both."
    if matches:
        return "SUPPORTED", matches[0], "The full statement matches after normalization."
    if conflicts:
        return "CONTRADICTED", *conflicts[0]
    if best:
        if CONDITION.search(best) or CONDITION.search(claim):
            return "UNSUPPORTED", best, "The claim and the policy do not match in full. Check the conditions."
        return "UNSUPPORTED", best, "Related wording alone cannot confirm the same subject, action and details."
    if not policy:
        return "UNSUPPORTED", "", "No policy evidence was provided."
    if not terms or terms & RELATED:
        return "UNSUPPORTED", "", "No policy statement establishes this claim."
    return "OFF_TOPIC", "", "No shared topic words were found in the policy."


def check_answer(reference: str, answer: str) -> list[dict[str, str]]:
    """Return one result per claim, in answer order. Evidence is a policy excerpt."""
    policy = []
    for source in split_claims(reference):
        if source.endswith("?"):
            continue
        fact = normalize(source)
        policy.append((source, fact, keywords(fact)))
    results = []
    for claim in split_claims(answer):
        verdict, evidence, reason = judge(claim, policy)
        results.append(dict(claim=claim, verdict=verdict, evidence=evidence, reason=reason))
    return results
