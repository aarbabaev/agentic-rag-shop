"""Execute a bounded plan, use results to refine retrieval, and cite the evidence."""

from datetime import datetime, date, timedelta, timezone
import re
from time import perf_counter

from planner import PRIVACY, rule_plan


DUBAI = timezone(timedelta(hours=4))
STATUS_ENGLISH = {"delivered": "delivered", "in_transit": "in transit", "payment_failed": "payment failed"}
STATUS_RUSSIAN = {"delivered": "доставлен", "in_transit": "в пути", "payment_failed": "оплата не прошла"}
FALLBACK_ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError)


class Agent:
    def __init__(self, orders, policies, planner=None, today=None):
        self.orders = orders
        self.policies = policies
        self.planner = planner
        self.today = today or (lambda: datetime.now(DUBAI).date())

    def answer(self, message, history):
        ru = bool(re.search(r"[а-яё]", message, re.I))
        result = {"answer": "", "citations": [], "trace": [], "suggestions": [], "mode": "local-rules"}
        trace = result["trace"]
        if PRIVACY.search(message):
            trace.append(event("plan", "denied", "Only the active shopper's purchases are available."))
            result["answer"] = (
                "Я могу показывать только покупки из вашего личного кабинета."
                if ru else "I can only show purchases from your account."
            )
            result["suggestions"] = suggestions(ru)
            return result

        plan_started = perf_counter()
        plan = rule_plan(message, history)
        rules_duration = elapsed_ms(plan_started)
        if self.planner:
            model_started = perf_counter()
            try:
                plan = self.planner.plan(message, history, plan)
                result["mode"] = "ollama"
            except FALLBACK_ERRORS:
                result["mode"] = "rules-fallback"
                trace.append(event("plan", "fallback", "Local model unavailable or invalid. Used the built-in planner.", model_started))
        details = f"Order action: {plan.order_action}. Policy topics: {', '.join(plan.topics) or 'none'}."
        plan_step = event("plan", "ok", details)
        plan_step["durationMs"] = elapsed_ms(plan_started) if result["mode"] == "ollama" else rules_duration
        trace.append(plan_step)

        paragraphs = []
        orders = self._retrieve_orders(plan, trace, paragraphs, ru)
        citations = result["citations"]
        for order in orders:
            citations.append({"label": f'{order["id"]} · {order["product"]}', "url": f'/#order-{order["id"]}'})
        if plan.order_action == "list" and orders:
            heading = "Последние покупки в вашем аккаунте" if ru else "Recent purchases in your account"
            paragraphs.append("\n".join([f"{heading} ({len(orders)})", *[order_line(order, ru) for order in orders]]))
        else:
            paragraphs.extend(order_details(order, ru) for order in orders)

        if plan.topics:
            query = message
            if plan.eligibility and orders:
                # The first retrieval can narrow the second. Product status and category are trusted store fields.
                query = f"{message} {policy_query_for(orders)}"
            started = perf_counter()
            passages = self.policies.search(query, plan.topics)
            trace.append(event("search_policies", "ok" if passages else "not_found", f"Retrieved {len(passages)} policy sections.", started))
            for passage in passages:
                citations.append(passage.citation)
                if ru and passage.summary_russian:
                    paragraphs.append(passage.summary_russian)
                else:
                    paragraphs.append(clean_excerpt(passage.text))

            if passages and plan.eligibility and orders and any(p.document == "return-policy" for p in passages):
                rules = self.policies.return_rules
                if rules:
                    started = perf_counter()
                    for order in orders:
                        paragraphs.append(return_decision(order, rules, self.today(), ru))
                    trace.append(event("check_return_eligibility", "ok", "Applied the store rules using delivery date and category.", started))
                else:
                    trace.append(event("check_return_eligibility", "unavailable", "The published return rules could not be loaded."))

        if not paragraphs:
            if plan.topics:
                paragraphs.append("Не нашёл подходящий раздел в правилах магазина." if ru else "I could not find a matching section in the store policies.")
            else:
                paragraphs.append("Могу проверить заказ, показать историю покупок или объяснить правила магазина." if ru else "I can check an order, show purchase history, or explain store policies.")
        result["answer"] = "\n\n".join(paragraphs)
        result["suggestions"] = suggestions(ru, orders, plan.topics)
        if any(step["tool"] == "get_order" and step["status"] == "not_found" for step in trace):
            # The public response for a foreign order must match a missing order, including its trace.
            for step in trace:
                step.pop("durationMs", None)
        return result

    def _retrieve_orders(self, plan, trace, paragraphs, ru):
        if plan.order_action == "none":
            return []
        if plan.order_ids:
            orders = []
            missing = False
            unavailable = False
            for order_id in plan.order_ids:
                started = perf_counter()
                try:
                    order = self.orders.get_order(order_id)
                    if order is None:
                        missing = True
                        trace.append(event("get_order", "not_found", "No matching order in the active account."))
                    else:
                        orders.append(order)
                        trace.append(event("get_order", "ok", "Found a matching order in the active account.", started))
                except FALLBACK_ERRORS:
                    unavailable = True
                    trace.append(event("get_order", "unavailable", "The order service could not be reached.", started))
            if missing:
                paragraphs.append("Не нашёл такой заказ в вашем аккаунте." if ru else "I couldn't find that order in your account.")
            if unavailable:
                paragraphs.append(unavailable_message(ru))
            return orders

        if plan.order_action == "detail":
            paragraphs.append("Укажите номер заказа, например NS-1049." if ru else "Please provide an order number, for example NS-1049.")
            return []

        started = perf_counter()
        try:
            orders = self.orders.list_orders()
            if plan.order_action in {"in_transit", "payment_failed"}:
                orders = [order for order in orders if order["status"] == plan.order_action]
            if plan.order_action == "latest":
                orders = orders[:1]
            orders = orders[:12]
        except FALLBACK_ERRORS:
            trace.append(event("list_orders", "unavailable", "The order service could not be reached.", started))
            paragraphs.append(unavailable_message(ru))
            return []
        trace.append(event("list_orders", "ok", f"Retrieved {len(orders)} matching orders for the active account.", started))
        if not orders:
            paragraphs.append("В вашем аккаунте нет подходящих заказов." if ru else "There are no matching purchases in your account.")
        return orders


def elapsed_ms(started):
    return round((perf_counter() - started) * 1_000, 1)


def event(tool, status, detail, started=None):
    step = {"tool": tool, "status": status, "detail": detail}
    if started is not None:
        step["durationMs"] = elapsed_ms(started)
    return step


def unavailable_message(ru):
    return "Сервис заказов сейчас недоступен. Попробуйте позже." if ru else "Order data is temporarily unavailable. Please try again."


def order_line(order, ru):
    status = (STATUS_RUSSIAN if ru else STATUS_ENGLISH).get(order["status"], order["status"])
    return f'• {order["id"]} · {order["product"]} · {order["placedOn"]} · {status}'


def order_details(order, ru):
    order_id = order["id"]
    product = order["product"]
    status = order["status"]
    payment = order["payment"]
    amount = f'{order["totalMinor"] / 100:,.2f} {order["currency"]}'
    status_label = (STATUS_RUSSIAN if ru else STATUS_ENGLISH).get(status, status)
    lines = [f'{order_id} · {product} · {status_label}.']
    if status == "in_transit" and order.get("estimatedDeliveryOn"):
        eta = order["estimatedDeliveryOn"]
        lines.append(f"Ориентировочная дата доставки — {eta}." if ru else f"Estimated delivery on {eta}.")
    if status == "delivered" and order.get("deliveredOn"):
        delivered = order["deliveredOn"]
        lines.append(f"Доставлен {delivered}." if ru else f"Delivered on {delivered}.")
    if payment["status"] == "failed":
        lines.append(f"Платёж на {amount} не прошёл." if ru else f"The {amount} payment failed.")
        if reason := payment.get("failureReason"):
            if ru and reason == "Card declined by your bank":
                reason = "Банк отклонил платёж по карте"
            lines.append(f"{reason}.")
    elif payment["status"] == "paid":
        lines.append(f"Оплачено {amount}." if ru else f"Paid {amount}.")
    return " ".join(lines)


def clean_excerpt(text):
    text = re.sub(r"\[([^\]]+)\]\([^()]+\)", r"\1", text)
    text = re.sub(r"(?m)^\s*[-*]\s+", "• ", text)
    return re.sub(r"\*\*|`", "", text).strip()


def policy_query_for(orders):
    related = []
    for order in orders:
        if order["status"] in {"in_transit", "payment_failed"}:
            related.append("orders awaiting delivery payment")
        if order["category"] in {"digital", "grocery", "personal_care"}:
            related.append("exceptions product category digital grocery personal care")
        else:
            related.append("standard return window")
    return " ".join(related)


def return_decision(order, rules, today, ru):
    order_id = order["id"]
    category = order["category"]
    if order["status"] == "payment_failed":
        message = "возврат недоступен, поскольку оплата не прошла." if ru else "the failed payment makes this order ineligible for a return."
    elif order["status"] != "delivered" or not order.get("deliveredOn"):
        message = "срок возврата начнётся после доставки." if ru else "the return window begins after delivery."
    elif category in rules["excludedCategories"]:
        message = "для этой категории стандартный возврат недоступен." if ru else "this category is excluded from standard returns."
    else:
        window = rules["categoryWindowDays"].get(category, rules["defaultWindowDays"])
        cutoff = date.fromisoformat(order["deliveredOn"]) + timedelta(days=window)
        if today > cutoff:
            message = f"срок стандартного возврата истёк {cutoff}." if ru else f"the standard return window closed on {cutoff}."
        elif category in rules["sealedCategories"]:
            message = f"срок до {cutoff} включительно. Товар должен быть неиспользованным, в закрытой заводской упаковке." if ru else f"the window runs through {cutoff}, provided the item is unused, unopened and factory sealed."
        else:
            message = f"срок возврата до {cutoff} включительно при соблюдении требований к состоянию товара." if ru else f"the return window runs through {cutoff}, subject to the item condition requirements."
    return f"{order_id} · {message}"


def suggestions(ru, orders=(), topics=()):
    order_id = orders[0]["id"] if len(orders) == 1 else None
    if order_id and "return-policy" not in topics:
        return [f"Можно ли вернуть {order_id}?", "Покажи мои покупки"] if ru else [f"Can I return {order_id}?", "Show my purchases"]
    if topics:
        return ["Как оформить возврат?", "Покажи мои покупки"] if ru else ["How do I start a return?", "Show my purchases"]
    return ["Где мой заказ?", "Как работает возврат?", "Покажи мои покупки"] if ru else ["Where is my order?", "What is the return policy?", "Show my purchases"]
