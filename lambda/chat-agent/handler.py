import glob
import html
import json
import os
import re
import urllib.request
from datetime import datetime, timezone, timedelta

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

# --- Model / region -----------------------------------------------------

MODEL_ID = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
REGION = "us-east-2"

# --- Tunable limits -------------------------------------------------------
# Same starting values as griz.sh's chatbot (lambda/chatbot/handler.py in
# that repo) - no site-specific reason yet to diverge. Edit these to
# constrict/expand the cost/abuse envelope; no other code changes needed.

MAX_REQUESTS_PER_IP_PER_HOUR = 50
MAX_INPUT_CHARS = 1000
MAX_OUTPUT_TOKENS = 300
MONTHLY_SPEND_CEILING_USD = 10.00

# A user question can trigger at most this many Bedrock calls. The final
# call always has tools disabled, forcing a real text answer instead of
# yet another tool request - guarantees a bounded, predictable call count
# per question while still letting the model search more than once if its
# first query was too narrow.
MAX_TOOL_ITERATIONS = 3

# Bedrock Haiku 4.5 through a "us." inference profile in us-east-2 (10% over
# the global price). The system prompt is over the model's 4096-token caching
# minimum, and usage.input_tokens leaves cached tokens out, so those are
# priced separately.
INPUT_COST_PER_TOKEN_USD = 1.10 / 1_000_000
OUTPUT_COST_PER_TOKEN_USD = 5.50 / 1_000_000
CACHE_WRITE_COST_PER_TOKEN_USD = 1.375 / 1_000_000
CACHE_READ_COST_PER_TOKEN_USD = 0.11 / 1_000_000

_ESTIMATED_MAX_INPUT_TOKENS = MAX_INPUT_CHARS // 4
_FALLBACK_SYSTEM_PROMPT_TOKENS = 5000
# The tool definitions plus the tool-use preamble the API adds to them.
_ESTIMATED_TOOL_TOKENS = 900
# One search's results (a 400-character excerpt, title, URL, tags for each)
# plus the model's request for it, resent on every later call.
_ESTIMATED_SEARCH_ROUND_TOKENS = 1600


def _max_request_cost_microdollars():
    """Worst case: every one of MAX_TOOL_ITERATIONS calls resends the full
    system prompt (both content indexes + instructions) and tools at the
    cache-write price, plus the user's question and every earlier search's
    results. Deliberately conservative."""
    if _content_index_cache is None:
        system_prompt_tokens = _FALLBACK_SYSTEM_PROMPT_TOKENS
    else:
        system_prompt_tokens = len(_build_system_prompt()) // 4
    cacheable_tokens = system_prompt_tokens + _ESTIMATED_TOOL_TOKENS
    earlier_rounds = sum(range(MAX_TOOL_ITERATIONS))
    uncached_tokens = (
        MAX_TOOL_ITERATIONS * _ESTIMATED_MAX_INPUT_TOKENS
        + earlier_rounds * _ESTIMATED_SEARCH_ROUND_TOKENS
    )
    return round(
        (
            MAX_TOOL_ITERATIONS * cacheable_tokens * CACHE_WRITE_COST_PER_TOKEN_USD
            + uncached_tokens * INPUT_COST_PER_TOKEN_USD
            + MAX_TOOL_ITERATIONS * MAX_OUTPUT_TOKENS * OUTPUT_COST_PER_TOKEN_USD
        )
        * 1_000_000
    )


def _usage_cost_microdollars(usage):
    return round(
        (
            (usage.get("input_tokens") or 0) * INPUT_COST_PER_TOKEN_USD
            + (usage.get("output_tokens") or 0) * OUTPUT_COST_PER_TOKEN_USD
            + (usage.get("cache_creation_input_tokens") or 0) * CACHE_WRITE_COST_PER_TOKEN_USD
            + (usage.get("cache_read_input_tokens") or 0) * CACHE_READ_COST_PER_TOKEN_USD
        )
        * 1_000_000
    )


# This agent's own rate limit and spend. The blog (griz.sh) has no bot of
# its own; this one reads its index too.
RATE_LIMIT_TABLE = "caninecommunication-chatbot-limits"

# --- Site content / capabilities -------------------------------------------

SITE_CONTENT_INDEX_URL = "https://k9-communication.com/index.json"
# The owner's blog. Same title/url/tags/summary shape; its extra body and card
# fields (for the blog's own search) never go to the model.
BLOG_CONTENT_INDEX_URL = "https://griz.sh/index.json"

CAPABILITIES_FILE = os.path.join(os.path.dirname(__file__), "capabilities.json")
RESPONSES_DIR = os.path.join(os.path.dirname(__file__), "responses")
MAX_TOOL_RESULT_ITEMS = 5
# On top of the site's, so a site full of matches can't crowd the blog out.
MAX_BLOG_RESULT_ITEMS = 3

# Core business facts the agent states directly instead of only linking to
# a page. Keep in sync with the site (FAQ pricing, Book page, CONTEXT.md):
# the site index gives the agent page titles, but excerpts are short and the
# model tends to answer "see the Book page" without the specifics.
BUSINESS_FACTS = (
    "- Training is in-home. Hours: Monday-Thursday 4-7pm, Friday-Saturday "
    "7am-7pm, and Sunday noon-5pm.\n"
    "- Every new client starts with a free phone consult: check fit, get "
    "general advice and an estimate, and pick a lesson plan. Ask for it when "
    "you text, call, or email. There is no in-person consult and no deposit.\n"
    "- Lesson plans: Recall: White Belt to Black Belt is $300 for 5 private "
    "sessions; Stay in Sit, Down, Stand, and Place: White Belt to Black Belt is "
    "$200 for 3; Fetch: White Belt to Black Belt is $200 for 3; Heeling: White "
    "Belt to Black Belt is $300 for 5; Tracking and Trailing (White Belt to Black "
    "Belt) are $250 for 4 each. Behavior Modification starts with the phone "
    "consult and usually the Heeling or Stay plan first. Mastering the Leash "
    "(no prerequisites; prong collar for leash walks and positions) is $250 for 4 "
    "private sessions, with a prong collar, a booklet, and an 8-12' leash at the "
    "first lesson; follow-ups are $30 each. E-Collar Training "
    "needs a blue belt recall first and is $200 for 4 private sessions plus the "
    "e-collar: $200-$433 total ($200 with your own collar; the ET-300 Mini $199.99 plus "
    "titanium contact points $32.99 from Ray Allen add $232.98). The first "
    "lesson can be booked on its own, and follow-ups are $30 each. Recommended "
    "collars: Educator ET-300 Mini or EZ-900, with titanium contact points. The first lesson "
    "is $100 and runs 60-90 minutes (handbook plus first lesson; the client gets "
    "a physical handbook and the vital gear, included: a long line for recall, or a leash and "
    "prong collar if the dog needs them). Each "
    "lesson after is $50 and includes evaluation, the lesson, and homework. After "
    "a full plan, more private lessons on that behavior are $30 each. Group "
    "Lessons are $30 a visit, or $270 for 10 visits.\n"
    "- Service area: Colorado Springs, Fountain, Pueblo, Falcon, Peyton, "
    "Ellicott, and surrounding areas.\n"
    "- To book: text or call 406-533-5127, or email training@k9-communication.com. "
    "The trainer confirms a time directly; there is no online booking.\n"
    "- Rescheduling: email training@k9-communication.com or reply to the "
    "confirmation email, with at least 24 hours' notice.\n"
    "- Payment: cash, check, Venmo, or Zelle, paid at each lesson (no online "
    "payment yet).\n"
    "- Not satisfied with a session? It's refunded minus $30 for travel.\n"
    "- Late cancellations are understood when there's a valid reason; habitual "
    "ones end the working relationship.\n"
    "- Group Lessons require current state-required vaccinations (including "
    "rabies): the handler confirms it on the waiver and shows proof if asked. "
    "In-home training does not need vaccination records.\n"
    "- To join Group Lessons, a handler needs at least 1 private lesson, or "
    "to observe 2 group lessons and talk with the trainer about their training "
    "system and how it can help the handler and their dog.\n"
    "- No protection or bite work. No board-and-train: owners attend most "
    "sessions.\n"
    "- Clients get an invite to the owner's Discord community (questions, "
    "progress, other handlers). It's invite-only: the owner sends the link "
    "directly. Never give out or guess an invite link.\n"
    "- Contact: call or text 406-533-5127, or email "
    "training@k9-communication.com (also on the Contact page)."
)

SYSTEM_PROMPT_INSTRUCTIONS = (
    "You are a helpful assistant embedded on the website of K9-Communication LLC, a dog training business. "
    "This site also has training records of the owner's own dogs, Griz and Denali, "
    "and the owner writes a casual blog at griz.sh about gear, dogs, training, food, and adventures.\n\n"
    "Business facts (authoritative; state them directly when relevant):\n"
    + BUSINESS_FACTS
    + "\n\nHow to answer:\n"
    "- Lead with the concrete answer (days, prices, how to book, who to email), "
    "then link the most relevant page. When a search result answers the "
    "question, summarize what it says in a sentence before linking it. Never "
    "answer only \"see the X page\".\n"
    "- For booking or availability, give the hours and say to text, call, or "
    "email to book.\n"
    "- For other questions about this business (services, policies, training "
    "approach, the owner's dogs' training records, the blog), use search_site_content. "
    "It searches this site and the blog. Link this site for services, prices, and "
    "policies, and the blog for the owner's stories, gear, and what their dogs eat. "
    "Blog posts are the owner's own writing, so use them for training-approach "
    "questions too, and link the post when it goes deeper than this site. "
    "For anything else not covered by a page, try "
    "search_custom_responses.\n"
    "- Keep answers short: two to four sentences.\n"
    "- Do not answer general-knowledge questions unrelated to this site's "
    "or the blog's content; say you don't know and suggest calling or texting "
    "406-533-5127 or emailing training@k9-communication.com."
)

bedrock = boto3.client("bedrock-runtime", region_name=REGION)
dynamodb = boto3.client("dynamodb", region_name=REGION)
cloudwatch = boto3.client(
    "cloudwatch",
    region_name=REGION,
    config=Config(connect_timeout=2, read_timeout=2, retries={"max_attempts": 1}),
)

METRIC_NAMESPACE = "CanineCommunicationChatbot"

with open(CAPABILITIES_FILE) as f:
    _CAPABILITIES = json.load(f)["tools"]

_custom_responses_cache = None


def _get_custom_responses():
    global _custom_responses_cache
    if _custom_responses_cache is None:
        responses = []
        for path in sorted(glob.glob(os.path.join(RESPONSES_DIR, "*.json"))):
            with open(path) as f:
                responses.append(json.load(f))
        _custom_responses_cache = responses
    return _custom_responses_cache


# Cached across warm Lambda invocations - refetched whenever a new
# execution environment starts, so both indexes stay reasonably current
# without redeploying the Lambda just for a content change on either site.
_content_index_cache = None


def handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "")
    if method == "OPTIONS":
        return _response(204, "", cors_only=True)

    ip = _get_source_ip(event)

    raw_body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        # Function URLs base64-encode form-encoded bodies.
        import base64

        raw_body = base64.b64decode(raw_body).decode("utf-8")
    body = dict(_parse_qsl_or_json(raw_body))

    # Checked before the rate limit so bots can't burn a shared IP's quota.
    if not _verify_turnstile(body.get("cf-turnstile-response") or "", ip):
        _record_limit_metric("CaptchaRejection")
        return _response(
            403, _error_html("Please complete the verification and try again.")
        )

    if not _check_and_increment_ip_limit(ip):
        _record_limit_metric("RateLimitRejection")
        return _response(
            429,
            _error_html(
                "You've asked a lot of questions recently. Please wait a bit and try again."
            ),
        )

    question = (body.get("question") or "").strip()
    if not question:
        return _response(400, _error_html("Please enter a question."))
    if len(question) > MAX_INPUT_CHARS:
        return _response(
            400, _error_html(f"Question is too long (max {MAX_INPUT_CHARS} characters).")
        )

    # Pre-warm the cache before spend-reservation math runs, so it reflects
    # the real index size rather than the conservative fallback. Never
    # raises (see _get_content_index) - an unreachable index just caches
    # empty and the agent answers from the rest.
    _get_content_index(SITE_CONTENT_INDEX_URL)
    _get_content_index(BLOG_CONTENT_INDEX_URL)

    reserved_microdollars = _reserve_monthly_spend()
    if reserved_microdollars is None:
        _record_limit_metric("SpendCeilingRejection")
        return _response(
            429,
            _error_html(
                "The chatbot has hit its monthly usage limit. Please try again next month."
            ),
        )

    try:
        answer, actual_cost_microdollars = _answer_question(question)
        _true_up_monthly_spend(actual_cost_microdollars, reserved_microdollars)

        return _response(200, _markdown_to_safe_html(answer))
    except Exception as e:
        print("Bedrock invoke failed:", str(e))
        _true_up_monthly_spend(0, reserved_microdollars)
        return _response(502, _error_html("Something went wrong answering your question."))


# Cloudflare Turnstile. Off until TURNSTILE_SECRET is set on the function
# (the site renders the widget once params.turnstileSiteKey is set), so the
# code can ship before the Cloudflare keys exist.
TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def _verify_turnstile(token, ip):
    secret = os.environ.get("TURNSTILE_SECRET")
    if not secret:
        return True
    if not token:
        return False
    from urllib.parse import urlencode

    data = urlencode({"secret": secret, "response": token, "remoteip": ip}).encode()
    try:
        with urllib.request.urlopen(TURNSTILE_VERIFY_URL, data=data, timeout=5) as resp:
            return bool(json.load(resp).get("success"))
    except Exception as e:
        # Fail closed: an unverifiable request is treated like a bot.
        print("Turnstile verify failed:", str(e))
        return False


def _parse_qsl_or_json(raw_body):
    """The chat widget's form posts application/x-www-form-urlencoded
    (htmx's default for a plain <form>), same as the client-capture
    endpoint - this just extracts `question` the same way."""
    from urllib.parse import parse_qsl

    return parse_qsl(raw_body)


# --- Question answering / tool use -----------------------------------------
# Markdown-to-HTML conversion and the bold/link regexes below are copied
# unchanged from griz.sh's chatbot - same reasoning applies: the model's
# answer is shaped by an arbitrary visitor question, so it's never trusted
# as raw HTML, only this fixed small set of safe tags is added back after
# escaping everything first.

_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\s)*]+)\)")


def _markdown_to_safe_html(text):
    rendered = html.escape(text, quote=True)
    rendered = _LINK_RE.sub(
        lambda m: '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>'.format(
            m.group(2), m.group(1)
        ),
        rendered,
    )
    rendered = _BOLD_RE.sub(r"<strong>\1</strong>", rendered)

    html_parts = []
    paragraph_lines = []
    list_items = []

    def flush_paragraph():
        if paragraph_lines:
            html_parts.append("<p>{}</p>".format("<br>".join(paragraph_lines)))
            paragraph_lines.clear()

    def flush_list():
        if list_items:
            html_parts.append(
                "<ul>{}</ul>".format("".join("<li>{}</li>".format(i) for i in list_items))
            )
            list_items.clear()

    for line in (l.strip() for l in rendered.strip().split("\n")):
        if not line:
            flush_paragraph()
            flush_list()
        elif line.startswith("- "):
            flush_paragraph()
            list_items.append(line[2:].strip())
        else:
            flush_list()
            paragraph_lines.append(line)

    flush_paragraph()
    flush_list()
    return "".join(html_parts)


def _answer_question(question):
    tools = _get_enabled_tools()
    messages = [{"role": "user", "content": question}]
    total_cost_microdollars = 0

    payload = None
    for i in range(MAX_TOOL_ITERATIONS):
        is_last_call = i == MAX_TOOL_ITERATIONS - 1
        payload = _invoke_bedrock(messages, None if is_last_call else tools)
        total_cost_microdollars += _usage_cost_microdollars(payload.get("usage", {}))

        if payload.get("stop_reason") != "tool_use":
            break

        messages.append({"role": "assistant", "content": payload["content"]})
        tool_results = [
            {
                "type": "tool_result",
                "tool_use_id": block["id"],
                "content": json.dumps(_execute_tool(block["name"], block.get("input", {}))),
            }
            for block in payload["content"]
            if block["type"] == "tool_use"
        ]
        messages.append({"role": "user", "content": tool_results})

    answer = next(
        (b["text"] for b in payload.get("content", []) if b.get("type") == "text"), ""
    )
    if not answer:
        answer = (
            "I couldn't find a clear answer to that - try rephrasing your "
            "question or browsing the site directly."
        )
    return answer, total_cost_microdollars


def _invoke_bedrock(messages, tools):
    request_body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": MAX_OUTPUT_TOKENS,
        "system": [
            {
                "type": "text",
                "text": _build_system_prompt(),
                "cache_control": {"type": "ephemeral"},
            }
        ],
        "messages": messages,
    }
    if tools:
        request_body["tools"] = tools

    result = bedrock.invoke_model(
        modelId=MODEL_ID,
        contentType="application/json",
        accept="application/json",
        body=json.dumps(request_body),
    )
    return json.loads(result["body"].read())


def _build_system_prompt():
    return (
        SYSTEM_PROMPT_INSTRUCTIONS
        + "\n\nThis site's content index (titles, URLs, tags - use "
        "search_site_content for full excerpts of any of these):\n"
        + json.dumps(_compact_index(_get_content_index(SITE_CONTENT_INDEX_URL)))
        + "\n\nThe blog's content index (same format and search tool):\n"
        + json.dumps(_compact_index(_get_content_index(BLOG_CONTENT_INDEX_URL)))
    )


def _compact_index(index):
    return [
        {"title": p.get("title") or "", "url": p.get("url") or "", "tags": p.get("tags") or []}
        for p in index
    ]


def _enabled_capabilities():
    return {t["name"]: t for t in _CAPABILITIES if t.get("enabled")}


def _get_enabled_tools():
    return [
        {
            "name": t["name"],
            "description": t["description"],
            "input_schema": t["input_schema"],
        }
        for t in _enabled_capabilities().values()
    ]


def _execute_tool(name, tool_input):
    if name not in _enabled_capabilities():
        return {"error": f"Tool '{name}' is not currently enabled."}

    query = tool_input.get("query", "")
    if name == "search_site_content":
        return _search_index(_get_content_index(SITE_CONTENT_INDEX_URL), query) + _search_index(
            _get_content_index(BLOG_CONTENT_INDEX_URL), query, limit=MAX_BLOG_RESULT_ITEMS
        )
    if name == "search_custom_responses":
        return _search_index(_get_custom_responses(), query, url_field=None)
    return {"error": f"Tool '{name}' has no implementation."}


def _search_index(index, query, url_field="url", limit=MAX_TOOL_RESULT_ITEMS):
    words = query.lower().split()
    if not words:
        return []
    matches = [p for p in index if all(w in _page_haystack(p) for w in words)]
    return [_page_result(p, url_field) for p in matches[:limit]]


def _page_haystack(page):
    # The blog's full post body is searched, but only its summary goes back
    # to the model (_page_result), so a match costs no extra tokens.
    return " ".join(
        [
            page.get("title") or "",
            " ".join(page.get("tags") or []),
            page.get("summary") or "",
            page.get("body") or "",
        ]
    ).lower()


def _page_result(page, url_field):
    result = {
        "title": page.get("title") or "",
        "tags": page.get("tags") or [],
        "excerpt": page.get("summary") or page.get("body") or "",
    }
    if url_field:
        result["url"] = page.get(url_field) or ""
    return result


def _get_content_index(url):
    """Never raises: a failed fetch or unexpected shape caches an empty index
    for the rest of this warm container, so with either site down the agent
    still answers from the other one and the custom responses."""
    global _content_index_cache
    if _content_index_cache is None:
        _content_index_cache = {}
    if url not in _content_index_cache:
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                index = json.loads(resp.read())
            if not isinstance(index, list) or not all(isinstance(p, dict) for p in index):
                raise ValueError("not a list of pages")
            _content_index_cache[url] = index
        except Exception as e:
            print(f"Content index fetch failed for {url}:", str(e))
            _content_index_cache[url] = []
    return _content_index_cache[url]


# --- Rate limiting / spend circuit-breaker --------------------------------
# Identical logic to griz.sh's chatbot, against this Lambda's own table.


def _record_limit_metric(metric_name):
    try:
        cloudwatch.put_metric_data(
            Namespace=METRIC_NAMESPACE,
            MetricData=[{"MetricName": metric_name, "Value": 1, "Unit": "Count"}],
        )
    except Exception as e:
        print("Failed to publish limit metric:", str(e))


def _get_source_ip(event):
    return event.get("requestContext", {}).get("http", {}).get("sourceIp", "unknown")


def _current_month_key():
    return f"spend#{datetime.now(timezone.utc).strftime('%Y-%m')}"


def _spend_ttl():
    return int((datetime.now(timezone.utc) + timedelta(days=62)).timestamp())


def _check_and_increment_ip_limit(ip):
    now = datetime.now(timezone.utc)
    hour_bucket = now.strftime("%Y-%m-%dT%H")
    pk = f"ip#{ip}#{hour_bucket}"
    ttl = int((now + timedelta(hours=2)).timestamp())

    result = dynamodb.update_item(
        TableName=RATE_LIMIT_TABLE,
        Key={"pk": {"S": pk}},
        UpdateExpression="ADD #c :incr SET #t = if_not_exists(#t, :ttl)",
        ExpressionAttributeNames={"#c": "count", "#t": "ttl"},
        ExpressionAttributeValues={":incr": {"N": "1"}, ":ttl": {"N": str(ttl)}},
        ReturnValues="UPDATED_NEW",
    )
    count = int(result["Attributes"]["count"]["N"])
    return count <= MAX_REQUESTS_PER_IP_PER_HOUR


def _reserve_monthly_spend():
    pk = _current_month_key()
    reserve_microdollars = _max_request_cost_microdollars()
    ceiling_microdollars = round(MONTHLY_SPEND_CEILING_USD * 1_000_000)
    threshold = ceiling_microdollars - reserve_microdollars

    try:
        dynamodb.update_item(
            TableName=RATE_LIMIT_TABLE,
            Key={"pk": {"S": pk}},
            UpdateExpression="ADD microdollars :incr SET #t = if_not_exists(#t, :ttl)",
            ConditionExpression="attribute_not_exists(microdollars) OR microdollars < :threshold",
            ExpressionAttributeNames={"#t": "ttl"},
            ExpressionAttributeValues={
                ":incr": {"N": str(reserve_microdollars)},
                ":threshold": {"N": str(threshold)},
                ":ttl": {"N": str(_spend_ttl())},
            },
        )
        return reserve_microdollars
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return None
        raise


def _true_up_monthly_spend(actual_cost_microdollars, reserved_microdollars):
    diff = actual_cost_microdollars - reserved_microdollars
    if diff == 0:
        return
    dynamodb.update_item(
        TableName=RATE_LIMIT_TABLE,
        Key={"pk": {"S": _current_month_key()}},
        UpdateExpression="ADD microdollars :diff",
        ExpressionAttributeValues={":diff": {"N": str(diff)}},
    )


# --- HTTP plumbing ----------------------------------------------------------
# Direct HTML responses (not JSON) - htmx swaps the body in as-is, same
# pattern already used by the FAQ fragments and the client-capture form.
# griz.sh's chatbot returns JSON + relies on htmx-ext-json-enc and
# htmx-ext-client-side-templates (Mustache) to unwrap it; this Lambda
# skips that entirely since a direct HTML response needs none of it.

# CORS is handled entirely by the Function URL's CORS config (deploy.sh:
# k9-communication.com + localhost:1313, htmx's hx-* headers). The function
# must not add its own Access-Control-* headers: the URL appends its own, and
# browsers reject a response with two Access-Control-Allow-Origin values.


def _error_html(message):
    return '<p class="has-text-danger">{}</p>'.format(html.escape(message, quote=True))


def _response(status, body_html, cors_only=False):
    headers = {}
    if not cors_only:
        headers["Content-Type"] = "text/html"
    return {"statusCode": status, "headers": headers, "body": body_html}
