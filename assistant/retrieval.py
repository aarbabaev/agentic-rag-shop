"""Policy retrieval and a read-only client for the storefront's scoped order API."""

from collections import Counter
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener


TOKENS = re.compile(r"[^\W\d_]+", re.UNICODE)
STOP_WORDS = set("the a an is i my in to what of on it can for how do and or это как мой моя мои в и на по можно ли у что для".split())


def tokens(value):
    return [part for part in TOKENS.findall(value.casefold()) if part not in STOP_WORDS]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, new_url):
        return None


def read_json(url, timeout, request=None):
    with build_opener(ProxyHandler({}), NoRedirect()).open(request or url, timeout=timeout) as response:
        data = response.read(256_001)
        if len(data) > 256_000:
            raise ValueError("Response exceeds the read limit")
        return json.loads(data)


class OrderSource:
    """The storefront chooses the identity. This client has no identity parameter."""

    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")

    def list_orders(self):
        return read_json(f"{self.base_url}/api/orders", timeout=3)

    def get_order(self, order_id):
        try:
            return read_json(f"{self.base_url}/api/orders/{quote(order_id, safe='')}", timeout=3)
        except HTTPError as error:
            if error.code == 404:
                return None
            raise


@dataclass(frozen=True)
class Passage:
    document: str
    title: str
    section: str
    text: str
    summary_russian: str

    @property
    def citation(self):
        return {"label": f"{self.title} · {self.section}", "url": f"/policies/{self.document}.md"}


class PolicyIndex:
    """Build a small lexical index over document sections and bilingual metadata."""

    def __init__(self, directory):
        directory = Path(directory)
        self.passages = []
        self.terms = []
        self.document_frequency = Counter()
        for path in sorted(directory.glob("*.md")):
            self._add_document(path)
        self.average_length = sum(sum(terms.values()) for terms in self.terms) / max(len(self.terms), 1)
        rules_path = directory / "return-rules.json"
        self.return_rules = json.loads(rules_path.read_text(encoding="utf-8")) if rules_path.exists() else None

    def _add_document(self, path):
        content = path.read_text(encoding="utf-8-sig")
        if not content.startswith("---\n"):
            return
        parts = content.split("---\n", 2)
        if len(parts) != 3:
            return
        _, metadata, body = parts
        fields = dict(line.split(":", 1) for line in metadata.splitlines() if ":" in line)
        if fields.get("id", "").strip() != path.stem:
            return
        title = fields.get("title", path.stem).strip().strip('"')
        tags = fields.get("tags", "")
        summary_russian = fields.get("summaryRu", "").strip().strip('"')
        sections = re.split(r"(?m)^## (.+)\n", body)
        for section, content in zip(sections[1::2], sections[2::2]):
            if section.casefold() in {"sources", "source", "references", "source notes", "amazon reference", "policy background"}:
                continue
            if not content.strip():
                continue
            terms = Counter(tokens(f"{title} {section} {section} {tags} {content}"))
            self.passages.append(Passage(path.stem, title, section, content.strip(), summary_russian))
            self.terms.append(terms)
            self.document_frequency.update(terms.keys())

    def search(self, query, documents, limit=3):
        query_by_document = {document: set(tokens(expand_query(query, document))) for document in documents}
        base_terms = set(tokens(query))
        matches = []
        for passage, terms in zip(self.passages, self.terms):
            if documents and passage.document not in documents:
                continue
            norm = 1.2 * (0.25 + 0.75 * sum(terms.values()) / self.average_length)
            score = 0.0
            for word in query_by_document.get(passage.document, base_terms):
                frequency = terms[word]
                if frequency:
                    count = self.document_frequency[word]
                    weight = math.log1p((len(self.passages) - count + 0.5) / (count + 0.5))
                    score += weight * frequency * 2.2 / (frequency + norm)
            if score > 0 or documents:
                matches.append((score, passage))
        ranked = [passage for _, passage in sorted(matches, key=lambda item: item[0], reverse=True)]
        best_by_document = {}
        for passage in ranked:
            best_by_document.setdefault(passage.document, passage)
        return list(best_by_document.values())[:limit]


def expand_query(query, document):
    def matches(pattern):
        return re.search(pattern, query, re.I)

    if document == "return-policy":
        if matches(r"awaiting delivery payment|before delivery|without delivery|in transit|не достав|в пути"):
            terms = "orders awaiting delivery payment begins actual delivery"
        elif matches(r"exceptions?|category|digital|grocery|personal care|excluded|исключен|категори|цифров|продукт|гигиен"):
            terms = "exceptions by product category grocery digital personal care factory sealed"
        else:
            terms = "standard return window calendar day eligible condition original packaging"
    elif document == "payments":
        if matches(r"retry|try again|another card|fix|повтор|исправ|друг\w* карт"):
            terms = "after decline check card expiry billing details available balance retry payment"
        elif matches(r"twice|statement|hold|authoriz|pending|posted|списа|блокир|резерв"):
            terms = "pending authorization posted charge reserves funds bank statement"
        else:
            terms = "failed payment means captured order unshipped recorded outcome"
    elif document == "damaged-or-wrong-item":
        terms = "report product issue damaged defective incorrect support packaging pictures calendar days"
    elif document == "deliveries" and matches(r"late|delay|past|overdue|задерж|опазд|просроч"):
        terms = "delivery estimate passed carrier notices update hours estimated date"
    elif document == "deliveries" and matches(r"missing|can't find|can’t find|не наш|пропал|не виж"):
        terms = "parcel shows delivered missing usual delivery spot accepted delivery photo scan"
    elif document == "refunds" and matches(r"bank|credit card|debit card|issued already|после возврата|банк|карт"):
        terms = "when funds appear issued credit debit card bank business days"
    elif document == "refunds" and matches(r"how long|timing|time frame|when|сколько|как долго|когда|срок"):
        terms = "when a refund is issued approved receiving inspecting up to 30 calendar days transit inspection issuance"
    else:
        terms = ""
    return f"{query} {terms}"
