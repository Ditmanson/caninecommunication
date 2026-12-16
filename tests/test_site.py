"""Builds the site with Hugo and checks the rendered output, the way a visitor sees it.

Run: python3 -m unittest discover tests
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from html import unescape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def setUpModule():
    global PUBLIC
    PUBLIC = tempfile.mkdtemp(prefix="k9-site-")
    subprocess.run(["hugo", "--quiet", "-d", PUBLIC], cwd=ROOT, check=True)


def tearDownModule():
    shutil.rmtree(PUBLIC, ignore_errors=True)


def page(path):
    with open(os.path.join(PUBLIC, path.strip("/"), "index.html"), encoding="utf-8") as f:
        return f.read()


def text(html):
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html)))


class HomePage(unittest.TestCase):
    def setUp(self):
        self.html = page("/")

    def test_headline_and_area_line(self):
        h1 = re.search(r"<h1\b[^>]*>(.*?)</h1>", self.html, re.S)
        self.assertIsNotNone(h1)
        self.assertEqual(text(h1.group(1)).strip(),
                         "Dog. Man’s Best Friend.")
        self.assertIn("Colorado Springs, Fountain, Pueblo", text(self.html))
        self.assertRegex(self.html, r'<a [^>]*href="/faq/location/"[^>]*>Details</a>')

    def test_sections_in_order(self):
        ids = ["hero", "how-it-works", "needs", "resume", "services", "pricing", "how-i-train", "book"]
        positions = [self.html.find(f'id="{i}"') for i in ids]
        self.assertNotIn(-1, positions, dict(zip(ids, positions)))
        self.assertEqual(positions, sorted(positions))

    def test_what_a_dog_needs(self):
        post = "https://griz.sh/posts/dogs-need-enrichment/"
        start = self.html.find('id="needs"')
        needs = self.html[start:self.html.find('id="resume"')]
        anchors = re.findall(r'href="' + re.escape(post) + r'#(\d)-[^"]+"', needs)
        self.assertEqual(anchors, [str(n) for n in range(1, 9)])
        self.assertIn(f'href="{post}"', needs)

    def test_chat_is_first_and_only_once(self):
        forms = [m.start() for m in re.finditer(r'<form\b[^>]*class="[^"]*k9-chat', self.html)]
        self.assertEqual(len(forms), 1)
        self.assertLess(forms[0], self.html.find('id="how-it-works"'))

    def test_suggested_questions(self):
        suggestions = [text(s).strip() for s in
                       re.findall(r'<button\b[^>]*class="[^"]*k9-suggest[^"]*"[^>]*>(.*?)</button>', self.html, re.S)]
        self.assertEqual(suggestions, [
            "How much does training cost?",
            "What does a training plan look like?",
        ])

    def test_no_logo_in_hero(self):
        hero = self.html[self.html.find('id="hero"'):self.html.find('id="how-it-works"')]
        self.assertNotIn("<img", hero)

    def test_book_a_consult_in_hero(self):
        hero = self.html[self.html.find('id="hero"'):self.html.find('id="how-it-works"')]
        self.assertIn("Book a consult", text(hero))

    def test_pricing_and_area_facts(self):
        pricing = text(self.html[self.html.find('id="pricing"'):self.html.find('id="how-i-train"')])
        for fact in ["Free phone consult", "$100", "$50", "Friday", "Saturday", "Colorado Springs"]:
            self.assertIn(fact, pricing)

    def test_no_placeholder_testimonial(self):
        self.assertNotIn('id="testimonial"', self.html)
        self.assertNotIn("Placeholder", text(self.html))

    def test_traditional_defined_at_first_mention(self):
        t = text(self.html).lower()
        first = t.find("traditional")
        self.assertNotEqual(first, -1)
        self.assertIn("escape and avoidance training", t[max(0, first - 80):first + 80])

    def test_links_to_how_dogs_learn(self):
        self.assertIn('href="/faq/how-dogs-learn/"', self.html)


class Phone(unittest.TestCase):
    def test_phone_on_book_contact_and_home(self):
        for path in ["/book/", "/contact/", "/"]:
            html = page(path)
            self.assertIn('href="tel:+14065335127"', unescape(html), path)
            self.assertIn("406-533-5127", text(html), path)

    def test_contact_page_is_not_placeholder(self):
        t = text(page("/contact/"))
        self.assertNotIn("aren’t live yet", t)
        self.assertIn("training@k9-communication.com", t)


INVITE = "https://discord.gg/AvS8RRSgJ"


class NotFound(unittest.TestCase):
    def test_404_is_styled_and_links_home(self):
        with open(os.path.join(PUBLIC, "404.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn("k9-hero-ripple", html)
        self.assertIn("Nothing here but paw prints", text(html))
        main = re.search(r"<main[^>]*>(.*?)</main>", html, re.S).group(1)
        self.assertIn('href="/"', main)

    def test_renamed_faqs_redirect(self):
        for old, new in [("/faq/leash-pressure/", "/faq/escape-and-avoidance/"),
                         ("/faq/secondary-reinforcers/", "/faq/reinforcers/")]:
            self.assertIn(f'url=https://k9-communication.com{new}"', page(old), old)

    def test_internal_links_end_in_a_slash(self):
        # A slashless link 301s to the slashed URL; Search Console flags each one.
        for root, _, files in os.walk(PUBLIC):
            for name in files:
                if name.endswith(".html"):
                    with open(os.path.join(root, name), encoding="utf-8") as f:
                        bad = re.findall(r'href="(/[\w/-]*[\w-])"', f.read())
                    self.assertEqual(bad, [], os.path.relpath(os.path.join(root, name), PUBLIC))


REVIEW = "https://g.page/r/CTvtm8mzbKl-EBM/review"


class ReviewPage(unittest.TestCase):
    def test_review_page_has_link_and_qr(self):
        html = page("/review/")
        self.assertIn(f'href="{REVIEW}"', html)
        self.assertRegex(html, r'<img [^>]*src="/images/google-review-qr\.png"')
        self.assertTrue(os.path.exists(os.path.join(PUBLIC, "images", "google-review-qr.png")))
        self.assertIn('<meta name="robots" content="noindex', html)

    def test_review_page_is_unlisted(self):
        with open(os.path.join(PUBLIC, "sitemap.xml"), encoding="utf-8") as f:
            self.assertNotIn("/review/", f.read())
        with open(os.path.join(PUBLIC, "index.json"), encoding="utf-8") as f:
            index = f.read()
        self.assertNotIn("/review/", index)
        self.assertNotIn(REVIEW, index)
        self.assertNotIn('href="/review/"', page("/"))


class ClientCommunity(unittest.TestCase):
    def test_invite_page_has_link_and_qr(self):
        html = page("/join-the-pack/")
        self.assertIn(f'href="{INVITE}"', html)
        self.assertRegex(html, r'<img [^>]*src="/images/discord-invite-qr\.png"')
        self.assertTrue(os.path.exists(os.path.join(PUBLIC, "images", "discord-invite-qr.png")))
        self.assertIn('<meta name="robots" content="noindex', html)

    def test_invite_page_is_unlisted(self):
        with open(os.path.join(PUBLIC, "sitemap.xml"), encoding="utf-8") as f:
            self.assertNotIn("join-the-pack", f.read())
        with open(os.path.join(PUBLIC, "index.json"), encoding="utf-8") as f:
            index = f.read()
        self.assertNotIn("join-the-pack", index)
        self.assertNotIn(INVITE, index)
        self.assertNotIn("join-the-pack", page("/"))

    def test_invite_link_only_on_invite_page(self):
        for root, _, files in os.walk(PUBLIC):
            for name in files:
                if name.endswith((".html", ".json", ".xml")):
                    rel = os.path.relpath(os.path.join(root, name), PUBLIC)
                    if rel.startswith("join-the-pack"):
                        continue
                    with open(os.path.join(root, name), encoding="utf-8") as f:
                        self.assertNotIn(INVITE, f.read(), rel)

    def test_book_page_mentions_community_without_link(self):
        t = text(page("/book/"))
        self.assertIn("Discord community", t)


class HowDogsLearn(unittest.TestCase):
    def test_page_exists_with_conditioning_copy(self):
        t = text(page("/faq/how-dogs-learn/"))
        self.assertIn("How do dogs learn?", t)
        self.assertIn("Classical conditioning", t)
        self.assertIn("Operant conditioning", t)


class Payments(unittest.TestCase):
    PAY_LABELS = ["Pay $30 deposit", "Pay $70 session remainder",
                  "Pay for 1-10 sessions", "Buy a pack after your deposit"]

    def live_page(self, path):
        out = tempfile.mkdtemp(prefix="k9-site-live-")
        self.addCleanup(shutil.rmtree, out, ignore_errors=True)
        subprocess.run(["hugo", "--quiet", "-d", out], cwd=ROOT, check=True,
                       env={**os.environ, "HUGO_PARAMS_PAYMENTSLIVE": "true"})
        with open(os.path.join(out, path.strip("/"), "index.html"), encoding="utf-8") as f:
            return f.read()

    def test_hidden_while_payments_are_off(self):
        for path in ["/book/", "/pay/", "/"]:
            self.assertNotIn("stripe.com", page(path), path)
        self.assertNotIn('href="/pay/"', page("/"))
        self.assertIn("isn’t open yet", text(page("/pay/")))

    def test_pay_page_when_payments_are_on(self):
        html = self.live_page("/pay/")
        for label in self.PAY_LABELS:
            self.assertIn(label, text(html))
        self.assertEqual(len(set(re.findall(r'href="(https://buy\.stripe\.com/[^"]+)"', html))), 4)
        self.assertIn('href="/pay/"', html)

    def test_book_page_when_payments_are_on(self):
        html = self.live_page("/book/")
        self.assertIn('href="/pay/"', html)
        self.assertNotRegex(text(html[html.find("k9-hero"):html.find("<footer")]), r"\$\d")
        self.assertNotIn("calendar.proton.me", html)


RESUME_VIDEOS = ["nDTvE199qhM", "6xY6tbOXQx8", "ytUBuQI52XQ", "V2qxq1B5FCA",
                 "SnMAGTHxG2Y", "cFSE0V6iDTQ", "1piLf035sk8"]


class DogsResume(unittest.TestCase):
    RECORD = "/training-records/dogs-of-k9-communication/"

    def test_record_embeds_every_video_and_links_its_services(self):
        html = page(self.RECORD)
        for vid in RESUME_VIDEOS:
            self.assertIn(vid, html, vid)
        for service in ["food-and-play-training", "escape-and-avoidance-training",
                        "e-collar-bootcamp", "fundamentals-with-kids", "group-lessons"]:
            self.assertIn(f'href="/services/{service}/', html, service)

    def test_fundamentals_with_kids_service(self):
        t = text(page("/services/fundamentals-with-kids/"))
        self.assertIn("Fundamentals with Kids", t)
        self.assertIn("adult, can do it reliably first", t)

    def test_home_carousel(self):
        home = page("/")
        start = home.find('id="resume"')
        self.assertNotEqual(start, -1)
        self.assertLess(home.find('id="how-it-works"'), start)
        self.assertLess(start, home.find('id="services"'))
        resume = home[start:home.find('id="services"')]
        self.assertEqual(text(re.search(r"<h2\b[^>]*>(.*?)</h2>", resume, re.S).group(1)).strip(),
                         "My dogs are my resume")
        # Kids handling big dogs leads; the rest follow the record's order.
        rail = re.findall(r'<a href="https://www\.youtube\.com/watch\?v=([\w-]+)"', resume)
        self.assertEqual(rail, RESUME_VIDEOS[-1:] + RESUME_VIDEOS[:-1])
        self.assertIn(f'href="{self.RECORD}', resume)
        # Players load on click, so the home page ships no YouTube iframes.
        self.assertNotIn("<iframe", resume)


def record_rows(dog):
    html = page(f"/training-records/{dog}/")
    return re.findall(r'<li>\s*<a href="([^"]+)">.*?</a>\s*<span class="k9-record-meta">(.*?)</span>', html, re.S)


class DogRecords(unittest.TestCase):
    def test_my_dogs_pinned_first_on_index(self):
        cards = re.findall(r'class="title is-5"><a href="([^"]+)"', page("/training-records/"))
        self.assertEqual(cards[:3], ["/training-records/dogs-of-k9-communication/",
                                     "/training-records/griz/", "/training-records/denali/"])
        self.assertNotIn("/training-records/records/", cards)

    def test_newest_first_with_puppy_work_at_the_bottom(self):
        rows = record_rows("griz")
        self.assertGreater(len(rows), 20)
        self.assertEqual(rows[0][0], "/training-records/records/my-dogs-are-my-resume/")
        self.assertEqual(rows[-1][0], "/training-records/records/griz-13-weeks-detection/")
        self.assertIn("11 wk", rows[-1][1])

    def test_two_dog_record_on_both_pages(self):
        url = "/training-records/records/sendaway-beginner/"
        self.assertIn(url, [r[0] for r in record_rows("griz")])
        denali = record_rows("denali")
        self.assertIn(url, [r[0] for r in denali])
        self.assertIn("10 yr", dict(denali)[url])

    def test_no_video_twice_on_one_dogs_page(self):
        for dog in ["griz", "denali"]:
            seen = {}
            for url, _ in record_rows(dog):
                for vid in set(re.findall(r"youtube(?:-nocookie)?\.com/embed/([\w-]{11})", page(url))):
                    self.assertNotIn(vid, seen, f"{vid} in {url} and {seen.get(vid)}")
                    seen[vid] = url

    def test_client_dog_record(self):
        rows = record_rows("donar")
        self.assertEqual(rows[0][0], "/training-records/records/donar-first-day/")
        self.assertIn("5 yr", rows[0][1])
        self.assertIn("/training-records/donar/", page("/training-records/"))

    def test_artemis_dog_page(self):
        html = page("/training-records/artemis/")
        self.assertIn("Day 1 plan", text(html))
        self.assertIn("/training-records/artemis/", page("/training-records/"))

    def test_artemis_first_day(self):
        rows = record_rows("artemis")
        self.assertEqual(rows[0][0], "/training-records/records/artemis-first-day/")
        self.assertIn("5 mo", rows[0][1])

    def test_old_griz_url_redirects(self):
        self.assertIn('url=https://k9-communication.com/training-records/griz/"', page("/training-records/griz-from-k9-communication/"))

    def test_gear_faqs_embed_their_video(self):
        for slug, vid in [("flat-collar", "fzAMa-VvzXk"), ("slip-collar", "CG1COnY4bFw"),
                          ("agitation-collar", "lARyDup85lU"), ("e-collar", "Ki8EG31XYqU"),
                          ("harness", "032e0MWPl4E"), ("prong-collar", "c-bvRYEpFLs"),
                          ("reinforcers", "W8seUewZZCY")]:
            self.assertIn(vid, page(f"/faq/{slug}/"), slug)
        self.assertIn('id="which-treats-i-use"', page("/faq/reinforcers/"))


class Plan(unittest.TestCase):
    ANCHOR = "/book/#how-we-make-your-plan"

    def test_book_page_explains_the_plan(self):
        html = page("/book/")
        self.assertIn('class="k9-thr"', html)
        steps = html[html.find('class="k9-steps"'):html.find('id="what-a-layered-plan-looks-like"')]
        self.assertEqual(len(re.findall(r"<li>", steps)), 5)
        t = text(html)
        self.assertLess(t.find("Where I train"), t.find("Phone Consult"))
        self.assertLess(t.find("Phone Consult"), t.find("How we make your plan"))
        self.assertNotIn("In-Home Consult", t)
        self.assertNotIn("deposit", t)

    def test_old_consult_url_redirects_to_book(self):
        self.assertIn('url=https://k9-communication.com/book/"', page("/services/in-home-consult/"))

    def test_home_steps(self):
        html = page("/")
        how = html[html.find('id="how-it-works"'):html.find('id="needs"')]
        steps = re.findall(r'<a href="([^"]*)">\s*<span class="k9-num">(\d)</span>', how)
        self.assertEqual(steps, [("/book/#phone-consult", "1"),
                                 ("https://griz.sh/posts/food-and-play/", "2"),
                                 ("https://griz.sh/posts/escape-and-avoidance/", "3"),
                                 ("/book/#what-a-layered-plan-looks-like", "4")])

    def test_foundation_services_say_why(self):
        ff = text(page("/services/food-and-play-training/"))
        self.assertLess(ff.find("Why we use it"), ff.find("Where we use it"))
        self.assertLess(ff.find("Where we use it"), ff.find("Reward markers"))
        self.assertIn(f'href="{self.ANCHOR}"', page("/services/food-and-play-training/"))
        ea = text(page("/services/escape-and-avoidance-training/"))
        self.assertLess(ea.find("Why we use it"), ea.find("How I use pressure"))
        self.assertLess(ea.find("Why it becomes rewarding"), ea.find("Why we layer food and play back in"))
        self.assertIn("Premack principle", ea)


class Services(unittest.TestCase):
    def test_lineup_starts_with_the_consult(self):
        html = page("/services/")
        titles = re.findall(r"<strong>(.*?)</strong>", html)
        self.assertEqual(titles, ["Private Lessons", "Bulletproof Recall",
                                  "Bulletproof: Sit, Down, Stand, Place, Stay"])
        card = text(html[html.find('class="is-first"'):])
        for fact in ("free phone consult", "$100 first lesson", "$50"):
            self.assertIn(fact, card)

    HIDDEN = ("master-the-leash", "obedience-fundamentals", "fundamentals-with-kids", "behavior-consult",
              "group-lessons", "e-collar-bootcamp", "scent-games", "managing-a-good-home")

    def test_hidden_services_reachable_by_url_only(self):
        listing, home = page("/services/"), page("/")
        with open(os.path.join(PUBLIC, "sitemap.xml"), encoding="utf-8") as f:
            sitemap = f.read()
        for slug in self.HIDDEN:
            with self.subTest(slug=slug):
                html = page(f"/services/{slug}/")
                self.assertIn("<h1", html)
                self.assertIn('content="noindex, nofollow"', html)
                self.assertNotIn(f'href="/services/{slug}/"', listing)
                self.assertNotIn(f'href="/services/{slug}/"', home)
                self.assertNotIn(f"/services/{slug}/", sitemap)

    def test_method_pages_kept_but_not_services(self):
        listing = page("/services/")
        for slug in ("food-and-play-training", "escape-and-avoidance-training", "capstone"):
            with self.subTest(slug=slug):
                self.assertNotIn(f'href="/services/{slug}/"', listing)
                self.assertIn("<h1", page(f"/services/{slug}/"))
        for slug in ("food-and-play-training", "escape-and-avoidance-training"):
            body = text(page(f"/services/{slug}/"))
            self.assertNotIn("1-2 sessions", body)
            self.assertNotIn("Requires:", body)

    def test_renamed_services_redirect(self):
        for old, new in [("fundamentals", "obedience-fundamentals"),
                         ("training-with-kids", "fundamentals-with-kids"),
                         ("recall", "bulletproof-recall"),
                         ("zero-to-bulletproof-recall", "bulletproof-recall"),
                         ("heeling", "master-the-leash")]:
            with self.subTest(old=old):
                self.assertIn(f'url=https://k9-communication.com/services/{new}/"', page(f"/services/{old}/"))

    def test_obedience_fundamentals_is_leash_recall_capstone(self):
        t = text(page("/services/obedience-fundamentals/"))
        self.assertLess(t.find("1. Master the Leash"), t.find("2. Bulletproof Recall"))
        self.assertLess(t.find("2. Bulletproof Recall"), t.find("3. Capstone"))

    def test_positions_layers_and_stay(self):
        t = text(page("/services/bulletproof-positions/"))
        for phrase in ("Food and play", "Train under stress", "style, speed, and reliability", "Place",
                       "$200 for 3 private sessions",
                       "a separate command", "Duration", "Distance"):
            self.assertIn(phrase, t)

    def test_pricing_is_lesson_plans_without_deposit(self):
        t = text(page("/faq/pricing/"))
        for fact in ("free phone consult", "$300", "$200", "60-90 minutes", "handbook", "long line",
                     "$100", "$50", "An evaluation", "Homework", "$30 a lesson"):
            self.assertIn(fact, t)
        for gone in ("deposit", "buyback", "In-Home Consult", "90% of its value"):
            self.assertNotIn(gone, t)

    def test_recall_layers_and_package(self):
        t = text(page("/services/bulletproof-recall/"))
        for phrase in ("Food and play", "Train under stress", "Bulletproof", "accountable", "long line", "$300 for 5 private sessions", "$30 each"):
            self.assertIn(phrase, t)

    def test_virtual_home_audit_prices(self):
        t = text(page("/services/managing-a-good-home/"))
        for price in ("$30", "$40", "$60"):
            self.assertIn(price, t)


class Pricing(unittest.TestCase):
    def test_equipment_is_not_required(self):
        self.assertIn("None of this is required", text(page("/faq/collars/")))
        t = text(page("/faq/pricing/"))
        self.assertNotIn('id="equipment"', page("/faq/pricing/"))
        self.assertNotIn("I require", t)
        self.assertNotIn("what equipment do I need", t)
        for path in ["/faq/first-session/", "/services/escape-and-avoidance-training/"]:
            self.assertNotRegex(text(page(path)), r"equipment you’ll need|need some equipment", path)

    def test_no_mileage_rate_in_faq(self):
        for root, _, files in os.walk(os.path.join(PUBLIC, "faq")):
            for name in files:
                with open(os.path.join(root, name), encoding="utf-8") as f:
                    self.assertNotRegex(f.read().lower(), r"mileage|0\.70", os.path.join(root, name))


class Search(unittest.TestCase):
    def test_home_title_targets_colorado_springs(self):
        title = text(re.search(r"<title>(.*?)</title>", page("/"), re.S).group(1)).strip()
        self.assertEqual(title, "Dog Trainer in Colorado Springs, CO | K9-Communication LLC")

    def test_business_name_everywhere(self):
        for root, _, files in os.walk(PUBLIC):
            for name in files:
                if name.endswith((".html", ".json", ".xml")):
                    with open(os.path.join(root, name), encoding="utf-8") as f:
                        self.assertNotIn("Canine Communication", f.read(), os.path.join(root, name))
        with open(os.path.join(ROOT, "lambda/chat-agent/handler.py"), encoding="utf-8") as f:
            self.assertIn("K9-Communication LLC", f.read())

    def test_every_page_has_description_and_canonical(self):
        for path in ["/", "/about/", "/services/", "/services/e-collar-bootcamp/",
                     "/faq/puppies/", "/dog-training-colorado-springs/"]:
            html = page(path)
            desc = re.search(r'<meta name="description" content="([^"]*)"', html)
            self.assertTrue(desc and 50 <= len(desc.group(1)) <= 160 and not desc.group(1).endswith("…"), path)
            self.assertIn(f'<link rel="canonical" href="https://k9-communication.com{path}">', html)

    def test_home_has_local_business_data(self):
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',
                                    page("/"), re.S).group(1))
        self.assertEqual(data["@type"], "LocalBusiness")
        self.assertEqual(data["telephone"], "+14065335127")
        self.assertIn("Colorado Springs, CO", [a["name"] for a in data["areaServed"]])

    def test_colorado_springs_page_linked_from_footer(self):
        self.assertIn('href="/dog-training-colorado-springs/"', page("/"))
        self.assertIn("Palmer Park", text(page("/dog-training-colorado-springs/")))

    def test_robots_points_to_sitemap(self):
        with open(os.path.join(PUBLIC, "robots.txt"), encoding="utf-8") as f:
            self.assertIn("Sitemap: https://k9-communication.com/sitemap.xml", f.read())

    def test_sitemap_has_no_empty_or_placeholder_pages(self):
        with open(os.path.join(PUBLIC, "sitemap.xml"), encoding="utf-8") as f:
            sitemap = f.read()
        for bad in ["/tags/", "/categories/", "placeholder"]:
            self.assertNotIn(bad, sitemap)
        self.assertIn("/dog-training-colorado-springs/", sitemap)


class Blog(unittest.TestCase):
    def test_nav_and_footer_link_to_the_blog(self):
        for path in ("/", "/faq/"):
            html = page(path)
            for part in ("header", "footer"):
                chunk = re.search(rf"<{part}>(.*?)</{part}>", html, re.S).group(1)
                self.assertRegex(chunk, r'href="https://griz\.sh/?"', f"{part} on {path}")
            self.assertNotIn("Follow Griz", html)


class GrizClaims(unittest.TestCase):
    def test_search_and_rescue_says_working_toward_certification(self):
        for path in ("/about/", "/faq/qualifications/", "/training-records/griz/"):
            with self.subTest(path=path):
                self.assertIn("working toward certification with NASAR and SARDOC", text(page(path)))

    def test_does_not_claim_protection_training(self):
        self.assertNotIn("obedience, and protection", text(page("/training-records/griz/")))
        self.assertIn("I don’t train protection", text(page("/faq/agitation-collar/")))


class DenaliClaims(unittest.TestCase):
    def test_well_mannered_anywhere_and_negative_reinforcement(self):
        for path in ("/about/", "/faq/collars/", "/training-records/denali/"):
            with self.subTest(path=path):
                body = text(page(path))
                self.assertNotRegex(body, r"(?i)light aversive|no collar in any environment")
                for claim in ("negative reinforcement with the e-collar", "without input from me", "prey animals"):
                    self.assertIn(claim, body)

    def test_asks_for_more_training(self):
        for path in ("/about/", "/training-records/denali/"):
            with self.subTest(path=path):
                body = text(page(path))
                self.assertNotRegex(body, r"(?i)mostly done|training is done")
                self.assertIn("asks for more", body)

    def test_about_dates(self):
        body = text(page("/about/"))
        for dates in ("2025-Present Griz", "2016-Present Denali"):
            self.assertIn(dates, body.replace("\u2013", "-"))


class TrainingClaims(unittest.TestCase):
    def test_negative_punishment_does_not_remove_freedom(self):
        for path in ("/", "/faq/training-styles/", "/services/food-and-play-training/",
                     "/services/escape-and-avoidance-training/"):
            with self.subTest(path=path):
                self.assertNotIn("fun, or freedom", text(page(path)))

    def test_food_and_play_matches_the_blog(self):
        body = text(page("/services/food-and-play-training/"))
        self.assertNotRegex(body, r"toys being put up|behaviors worse")
        for claim in ("uh-uhhh", "can’t cause any trauma"):
            self.assertIn(claim, body)

    def test_2025_dopamine_study_claims_what_it_found(self):
        self.assertNotIn("shifts to the warning cue", text(page("/services/escape-and-avoidance-training/")))


class ECollars(unittest.TestCase):
    def test_faq_is_the_invisible_leash_and_negative_reinforcement_only(self):
        body = text(page("/faq/e-collar/"))
        self.assertNotRegex(body, r"(?i)punish|superstitio")
        self.assertIn("invisible leash", body)
        self.assertIn("15%", body)

    def test_training_page_is_negative_reinforcement_only(self):
        body = text(page("/services/e-collar-bootcamp/"))
        self.assertNotRegex(body, r"(?i)punish|high stimulation")
        for expected in ("invisible leash", "negative reinforcement", "15%", "neutralization"):
            self.assertIn(expected, body)


class GroupClasses(unittest.TestCase):
    def test_schedule_in_main_menu_and_linked_from_group_lessons(self):
        self.assertIn('href="/group-classes/"', page("/"))
        self.assertIn('href="/group-classes/"', page("/services/group-lessons/"))

    def test_upcoming_class_is_listed_before_its_date(self):
        url = "/group-classes/2026-12-11-recall/"
        self.assertIn(url, page("/group-classes/"))
        body = text(page(url))
        self.assertIn("Friday, December 11, 2026 · 1pm", body)
        self.assertIn("google.com/maps?q=38.974978,-104.575311", page(url))
        for dog in ["denali", "donar", "artemis"]:
            self.assertIn(f'href="/training-records/{dog}/"', page(url))
            self.assertNotIn(url, [r[0] for r in record_rows(dog)])


class Links(unittest.TestCase):
    def test_internal_links_and_anchors_resolve(self):
        broken = set()
        for root, _, files in os.walk(PUBLIC):
            for name in files:
                if not name.endswith(".html"):
                    continue
                with open(os.path.join(root, name), encoding="utf-8") as f:
                    for href in re.findall(r'href="(/[^"]*)"', f.read()):
                        path, _, frag = href.partition("#")
                        target = os.path.join(PUBLIC, path.lstrip("/"))
                        if os.path.isdir(target):
                            target = os.path.join(target, "index.html")
                        if not os.path.exists(target):
                            broken.add(href)
                        elif frag and target.endswith(".html"):
                            with open(target, encoding="utf-8") as t:
                                if f'id="{frag}"' not in t.read():
                                    broken.add(href)
        self.assertEqual(broken, set())


if __name__ == "__main__":
    unittest.main()
