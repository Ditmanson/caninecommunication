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


# Builds as of a fixed day, so date-gated pages (class sign-up forms) test the same every day.
CLOCK = "2026-12-17T12:00:00-07:00"


def setUpModule():
    global PUBLIC
    PUBLIC = tempfile.mkdtemp(prefix="k9-site-")
    subprocess.run(["hugo", "--quiet", "--clock", CLOCK, "-d", PUBLIC], cwd=ROOT, check=True)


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
                         "In-home dog training in Colorado Springs, CO K9-Training System")
        self.assertIn("Colorado Springs, Fountain, Pueblo", text(self.html))
        self.assertRegex(self.html, r'<a [^>]*href="/faq/location/"[^>]*>Details</a>')

    def test_sections_in_order(self):
        ids = ["hero", "how-it-works", "resume", "services", "pricing", "book"]
        positions = [self.html.find(f'id="{i}"') for i in ids]
        self.assertNotIn(-1, positions, dict(zip(ids, positions)))
        self.assertEqual(positions, sorted(positions))

    def test_no_dog_needs_section(self):
        self.assertNotIn('id="needs"', self.html)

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
        pricing = text(self.html[self.html.find('id="pricing"'):self.html.find('id="book"')])
        for fact in ["Free phone consult", "$100", "$50", "Friday", "Saturday", "Colorado Springs"]:
            self.assertIn(fact, pricing)

    def test_no_placeholder_testimonial(self):
        self.assertNotIn('id="testimonial"', self.html)
        self.assertNotIn("Placeholder", text(self.html))

    def test_traditional_defined_at_first_mention(self):
        t = text(self.html).lower()
        first = t.find("traditional")
        if first == -1:
            return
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


class MeetingPage(unittest.TestCase):
    """/tylermuto/: a hidden page for one meeting."""
    def test_sections_in_order(self):
        html = page("/tylermuto/")
        ids = ["core-values", "how-it-works", "resume", "services", "belts", "group-classes",
               "upcoming-classes", "what-i-dont-understand", "where-do-i-place-my-time", "goals"]
        positions = [html.find(f'id="{i}"') for i in ids]
        self.assertNotIn(-1, positions, dict(zip(ids, positions)))
        self.assertEqual(positions, sorted(positions))

    def test_hidden_from_the_rest_of_the_site(self):
        self.assertIn('<meta name="robots" content="noindex', page("/tylermuto/"))
        for root, _, files in os.walk(PUBLIC):
            for name in files:
                rel = os.path.relpath(os.path.join(root, name), PUBLIC)
                if name.endswith((".html", ".json", ".xml", ".txt")) and not rel.startswith(("tylermuto", "tylermutto")):
                    with open(os.path.join(root, name), encoding="utf-8") as f:
                        self.assertNotIn("tylermuto", f.read(), rel)


class ChatIndex(unittest.TestCase):
    """index.json feeds the chat agent's search_site_content tool."""
    def setUp(self):
        with open(os.path.join(PUBLIC, "index.json"), encoding="utf-8") as f:
            self.pages = {p["url"]: p for p in json.load(f)}

    def test_text_is_plain_not_html_entities(self):
        p = self.pages["https://k9-communication.com/faq/how-dogs-learn/"]
        for field in ("summary", "body"):
            self.assertNotIn("&rsquo;", p[field], field)
        self.assertIn("Dogs don’t understand English", p["summary"])
        self.assertLessEqual(len(p["summary"]), 400)

    def test_body_holds_the_whole_page(self):
        p = self.pages["https://k9-communication.com/faq/how-dogs-learn/"]
        self.assertIn("B.F. Skinner", p["body"])
        self.assertNotIn("B.F. Skinner", p["summary"])


class LocalFacts(unittest.TestCase):
    """Hours and service area match the Google Business Profile."""
    HOURS = "Monday–Thursday 4–7pm, Friday–Saturday 7am–7pm, and Sunday noon–5pm"
    AREAS = "Colorado Springs, Fountain, Pueblo, Falcon, Peyton, Ellicott"

    def schema(self, path):
        return [json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page(path), re.S)]

    def test_hours_and_areas_on_pages(self):
        for path in ["/", "/book/", "/dog-training-colorado-springs/", "/faq/booking-rescheduling/"]:
            t = text(page(path))
            self.assertNotIn("3:30", t, path)
            self.assertNotIn("Woodland Park", t, path)
        self.assertIn(self.HOURS, text(page("/dog-training-colorado-springs/")))
        self.assertIn(self.HOURS, text(page("/faq/booking-rescheduling/")))
        self.assertIn(self.AREAS, text(page("/faq/location/")))
        book = text(page("/book/"))
        for slot in ("4–7pm", "7am–7pm", "Sunday", "noon–5pm"):
            self.assertIn(slot, book)

    def test_business_schema(self):
        biz = self.schema("/")[0]
        hours = {(tuple(h["dayOfWeek"]) if isinstance(h["dayOfWeek"], list) else (h["dayOfWeek"],), h["opens"], h["closes"])
                 for h in biz["openingHoursSpecification"]}
        self.assertEqual(hours, {(("Monday", "Tuesday", "Wednesday", "Thursday"), "16:00", "19:00"),
                                 (("Friday", "Saturday"), "07:00", "19:00"),
                                 (("Sunday",), "12:00", "17:00")})
        self.assertEqual([a["name"] for a in biz["areaServed"]],
                         [f"{c}, CO" for c in self.AREAS.split(", ")])
        self.assertIn("https://www.google.com/maps?cid=9126945639280405819", biz["sameAs"])
        self.assertEqual(biz["address"]["addressLocality"], "Colorado Springs")

    def test_service_pages_have_schema_and_local_titles(self):
        path = "/services/recall-white-belt-to-black-belt/"
        svc = self.schema(path)[0]
        self.assertEqual(svc["@type"], "Service")
        self.assertEqual(svc["offers"]["price"], "300")
        self.assertEqual(svc["provider"]["@id"], "https://k9-communication.com/#business")
        title = text(re.search(r"<title>(.*?)</title>", page(path), re.S).group(1)).strip()
        self.assertEqual(title, "Dog Recall Training in Colorado Springs | K9-Communication LLC")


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
                 "p4kBVAwu5z4", "cFSE0V6iDTQ", "1piLf035sk8"]


class DogsResume(unittest.TestCase):
    RECORD = "/training-records/dogs-of-k9-communication/"

    def test_record_embeds_every_video_and_links_its_services(self):
        html = page(self.RECORD)
        for vid in RESUME_VIDEOS:
            self.assertIn(vid, html, vid)
        for href in ["/services/food-and-play-training/", "/services/escape-and-avoidance-training/", "/group-classes/"]:
            self.assertIn(f'href="{href}', html, href)

    def test_fundamentals_with_kids_service(self):
        t = text(page("/archive/fundamentals-with-kids/"))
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


def class_rows_for(dog):
    """(href, hidden) for each group class listed on a dog's record page."""
    html = page(f"/training-records/{dog}/")
    return [(href, bool(hid)) for hid, href in
            re.findall(r'<li data-class-end="[^"]+"( hidden)?>\s*<a href="([^"]+)"', html)]


class DogClasses(unittest.TestCase):
    # CLOCK is Dec 17: Dec 11 is past, Dec 18 is upcoming.
    def test_every_dog_lists_the_classes_it_attended(self):
        for dog in ("griz", "denali", "donar", "artemis"):
            rows = dict(class_rows_for(dog))
            self.assertIn("/group-classes/2026-12-11-recall/", rows, dog)
            self.assertFalse(rows["/group-classes/2026-12-11-recall/"], dog)

    def test_a_class_shows_on_records_only_after_its_day(self):
        rows = dict(class_rows_for("donar"))
        self.assertTrue(rows["/group-classes/2026-12-18-recall/"])

    def test_class_rows_say_group_class(self):
        html = page("/training-records/donar/")
        li = html[html.index('href="/group-classes/2026-12-11-recall/"'):]
        self.assertIn("Group class", text(li[:li.index("</li>")]))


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
        self.assertIn("/training-records/artemis/", page("/training-records/"))

    def test_client_dog_pages_go_straight_to_records(self):
        # Bio and the short version, then the records: no old plan or next steps.
        for dog in ("donar", "artemis"):
            t = text(page(f"/training-records/{dog}/"))
            for gone in ("The plan", "Next steps", "Day 1 plan", "Granny"):
                self.assertNotIn(gone, t, dog)
            self.assertLess(t.find("The short version"), t.find("Training records"), dog)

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
    ANCHOR = "/book/#how-we-make-custom-plans"

    def test_book_page_explains_the_plan(self):
        html = page("/book/")
        self.assertIn('class="k9-thr"', html)
        steps = html[html.find('class="k9-steps"'):html.find('id="what-a-layered-plan-looks-like"')]
        self.assertEqual(len(re.findall(r"<li>", steps)), 5)
        t = text(html)
        self.assertLess(t.find("Where I train"), t.find("Phone Consult"))
        self.assertLess(t.find("Phone Consult"), t.find("How we make custom plans"))
        self.assertNotIn("In-Home Consult", t)
        self.assertNotIn("deposit", t)

    def test_old_consult_url_redirects_to_book(self):
        self.assertIn('url=https://k9-communication.com/book/"', page("/services/in-home-consult/"))

    def test_foundation_services_say_why(self):
        ff = text(page("/services/food-and-play-training/"))
        self.assertLess(ff.find("Why we use it"), ff.find("Where we use it"))
        self.assertLess(ff.find("Where we use it"), ff.find("Reward markers"))
        self.assertIn(f'href="{self.ANCHOR}"', page("/services/food-and-play-training/"))
        ea = text(page("/services/escape-and-avoidance-training/"))
        self.assertLess(ea.find("Why we use it"), ea.find("How I use pressure"))
        self.assertLess(ea.find("Why it becomes rewarding"), ea.find("Why we layer food and play back in"))
        self.assertIn("Premack principle", ea)


LADDERS = {"recall": "Recall: White Belt to Black Belt",
           "stay": "Stay in Sit, Down, Stand, and Place: White Belt to Black Belt",
           "fetch": "Fetch: White Belt to Black Belt",
           "heeling": "Heeling: White Belt to Black Belt",
           "tracking": "Tracking: White Belt to Black Belt",
           "trailing": "Trailing: White Belt to Black Belt"}


def ladder(skill):
    return f"/services/{skill}-white-belt-to-black-belt/"


TRAINING_SYSTEM = ["Xy0I6Ji_xxw", "JVEFZkgIzSw", "bg0ODmwBcLA", "qUJsWjfZWYE"]


class TrainingSystem(unittest.TestCase):
    def setUp(self):
        html = page("/")
        self.how = html[html.find('id="how-it-works"'):html.find('id="resume"')]

    def test_carousel_under_how_it_works(self):
        self.assertIn("The Training System", text(self.how))
        rail = re.findall(r'<a href="https://www\.youtube\.com/watch\?v=([\w-]+)"', self.how)
        self.assertEqual(rail, TRAINING_SYSTEM)
        self.assertNotIn("<iframe", self.how)  # players load on click
        self.assertNotIn("k9-sessions", self.how)

    def test_operant_conditioning_caption_has_the_quadrant(self):
        captions = re.split(r'class="k9r-cap-item', self.how)[1:]
        self.assertEqual(len(captions), 4)
        self.assertIn("k9-quadrant", captions[1])
        self.assertEqual([c for c in captions if "k9-quadrant" in c], [captions[1]])
        self.assertIn('href="/faq/how-dogs-learn/"', captions[1])

    def test_carousel_component_ships_once(self):
        self.assertEqual(page("/").count("Alpine.data('k9Stage'"), 1)

    def test_how_i_train_is_gone(self):
        self.assertNotIn('id="how-i-train"', page("/"))


class VideoLinks(unittest.TestCase):
    def test_operant_conditioning_links_go_to_the_video(self):
        for path in ["/faq/how-dogs-learn/", "/faq/training-styles/",
                     "/services/food-and-play-training/", "/services/escape-and-avoidance-training/"]:
            html = page(path)
            self.assertIn("youtube.com/watch?v=JVEFZkgIzSw", html, path)
            self.assertNotIn("operant-conditioning-positive", html, path)

    def test_stress_and_habit_links(self):
        for path in ["/belts/", "/services/recall-white-belt-to-black-belt/", "/services/escape-and-avoidance-training/"]:
            self.assertIn("youtube.com/watch?v=qUJsWjfZWYE", page(path), path)
        for path in ["/services/behavior-modification/", "/faq/how-dogs-learn/"]:
            self.assertIn("youtube.com/watch?v=bg0ODmwBcLA", page(path), path)


class Services(unittest.TestCase):
    def test_lineup_starts_with_the_consult(self):
        html = page("/services/")
        titles = re.findall(r"<strong>(.*?)</strong>", html)
        self.assertEqual(titles, ["Private Lessons"] + list(LADDERS.values()) + ["Mastering the Leash", "Behavior Modification", "E-Collar Training"])
        card = text(html[html.find('class="is-first"'):])
        for fact in ("free phone consult", "$100 first lesson", "$50"):
            self.assertIn(fact, card)

    ARCHIVED = ("obedience-fundamentals", "fundamentals-with-kids",
                "group-lessons", "scent-games", "managing-a-good-home",
                "bulletproof-recall", "bulletproof-positions", "bulletproof-fetch")

    def test_old_services_are_archived(self):
        listing, home = page("/services/"), page("/")
        with open(os.path.join(PUBLIC, "sitemap.xml"), encoding="utf-8") as f:
            sitemap = f.read()
        for slug in self.ARCHIVED:
            with self.subTest(slug=slug):
                html = page(f"/archive/{slug}/")
                self.assertIn("this service is retired", text(html))
                self.assertIn('content="noindex, nofollow"', html)
                self.assertNotIn(f"/archive/{slug}/", listing + home + sitemap)
                self.assertFalse(os.path.exists(os.path.join(PUBLIC, "services", slug, "index.html"))
                                 and "http-equiv" not in page(f"/services/{slug}/"))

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

    def test_old_urls_redirect(self):
        for old, new in [("recall", ladder("recall")),
                         ("zero-to-bulletproof-recall", ladder("recall")),
                         ("bulletproof-recall", ladder("recall")),
                         ("bulletproof-positions", ladder("stay")),
                         ("bulletproof-fetch", ladder("fetch")),
                         ("behavior-consult", "/services/behavior-modification/"),
                         ("master-the-leash", "/services/mastering-the-leash/"),
                         ("heeling", "/services/heeling-white-belt-to-black-belt/"),
                         ("fundamentals", "/archive/obedience-fundamentals/"),
                         ("training-with-kids", "/archive/fundamentals-with-kids/")]:
            with self.subTest(old=old):
                self.assertIn(f'url=https://k9-communication.com{new}"', page(f"/services/{old}/"))

    def test_fetch_priorities_and_package(self):
        t = text(page(ladder("fetch")))
        for phrase in ("wants the ball", "brings it back", "drops it", "Chase and reward first", "force fetching",
                       "a reward we can use in the real world", "finish work", "Scent retrieves",
                       "$200 for 3 private sessions", "long line for the toy", "New food and play tactics",
                       "New tactics under stress"):
            self.assertIn(phrase, t)
        self.assertNotIn("Luring and reward", t)
        self.assertNotIn("Leash pressure around distractions", t)
        self.assertNotIn("bulletproof that fetch", t)
        self.assertLess(t.find("wants the ball"), t.find("The dog brings it back"))
        self.assertLess(t.find("The dog brings it back"), t.find("The dog drops it"))

    def test_stay_brown_is_in_motion(self):
        t = text(page(ladder("stay")))
        for phrase in ("Place", "$200 for 3 private sessions", "a separate command", "Duration", "Distance",
                       "out of a heel", "another command"):
            self.assertIn(phrase, t)
        purple = t.split("Purple belt")[-1].split("Brown belt")[0]
        self.assertIn("To earn brown, we put the positions in motion", purple)
        self.assertNotIn("finish work", purple.lower())

    def test_pricing_is_lesson_plans_without_deposit(self):
        html = page("/faq/pricing/")
        t = text(html)
        for fact in ("free phone consult", "$300", "$200", "60-90 minutes", "handbook", "long line",
                     "$100", "$50", "An evaluation", "Homework", "$30 a lesson", *LADDERS.values()):
            self.assertIn(fact, t)
        for skill in LADDERS:
            self.assertIn(f'href="{ladder(skill)}"', html)
        for gone in ("deposit", "buyback", "In-Home Consult", "90% of its value", "Bulletproof"):
            self.assertNotIn(gone, t)

    def test_recall_package(self):
        t = text(page(ladder("recall")))
        for phrase in ("Food and play first", "Then, train under stress", "long line",
                       "$300 for 5 private sessions", "$30 each", "New food and play tactics"):
            self.assertIn(phrase, t)

    def test_heeling_tracking_trailing_packages(self):
        for skill, price, gear in (("heeling", "$300 for 5 private sessions", ("handbook", "leash", "prong collar")),
                                   ("tracking", "$250 for 4 private sessions", ("long line", "booklet", "article")),
                                   ("trailing", "$250 for 4 private sessions", ("long line", "booklet", "article"))):
            with self.subTest(skill=skill):
                t = text(page(ladder(skill)))
                self.assertIn(price, t)
                package = t[t.index("The package"):t.index("What to expect")]
                self.assertIn("On the first lesson, you get", package)
                for item in gear:
                    self.assertIn(item, package)

    def test_every_lesson_plan_lists_first_lesson_gear_in_the_package(self):
        for url in [ladder(s) for s in LADDERS] + ["/services/mastering-the-leash/"]:
            with self.subTest(url=url):
                t = text(page(url))
                self.assertLess(t.index("The package"), t.index("On the first lesson, you get"))
                self.assertLess(t.index("On the first lesson, you get"), t.index("What to expect"))

    def test_behavior_modification_uses_a_purple_belt_tool(self):
        html = page("/services/behavior-modification/")
        t = text(html)
        for phrase in ("interrupt the bad habit", "instill our new habit", "purple belt", "free phone consult"):
            self.assertIn(phrase, t)
        for skill in ("heeling", "stay"):
            self.assertIn(f'href="{ladder(skill)}"', html)
        self.assertNotIn("$400", t)

    def test_virtual_home_audit_prices(self):
        t = text(page("/archive/managing-a-good-home/"))
        for price in ("$30", "$40", "$60"):
            self.assertIn(price, t)


class Belts(unittest.TestCase):
    """Each skill's white-to-black ladder is its service page; /belts/ explains the model."""

    def test_index_explains_model_exceptions_and_lists_ladders(self):
        html = page("/belts/")
        t = text(html)
        for step in ("on a cue, every time, in a distraction-free environment",
                     "Bulletproofed in the real world, under distractions", "Finish work", "Find a trial",
                     "Chase replaces luring", "force fetching replaces leash pressure",
                     "out of a heel, or in the middle of another command", "Tracking and trailing"):
            self.assertIn(step, t)
        for skill in LADDERS:
            self.assertIn(f'href="{ladder(skill)}"', html)

    def test_each_ladder_goes_white_to_black(self):
        for skill in LADDERS:
            with self.subTest(skill=skill):
                html = page(ladder(skill))
                belts = re.findall(r'<summary><h2 id="?([a-z]+)-belt"?>', html)
                self.assertEqual(belts, ["white", "blue", "purple", "brown", "black"])
                t = text(html).lower()
                if skill not in ("tracking", "trailing"):  # the exception: no leash pressure ladder
                    self.assertIn("how a dog moves up", t)
                for gone in ("jiu jitsu", "comments", "tricks"):
                    self.assertNotIn(gone, t)
                self.assertNotRegex(html, r"griz\.sh/posts/[a-z-]*white-belt")

    def test_finish_work_is_the_step_to_brown(self):
        for skill in ("recall", "fetch"):
            with self.subTest(skill=skill):
                t = text(page(ladder(skill)))
                purple = t.split("Purple belt")[-1].split("Brown belt")[0]
                self.assertIn("To earn brown, it\u2019s time for finish work", purple)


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
        for path in ["/", "/about/", "/services/", "/services/recall-white-belt-to-black-belt/",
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
        self.assertNotRegex(body, r"(?i)go up if|collar-dumb|collar-savvy")

    def test_mastering_the_leash_is_a_prong_collar_and_four_lessons(self):
        html = page("/services/mastering-the-leash/")
        body = text(html)
        self.assertNotIn("Requires:", body)
        self.assertIn("c-bvRYEpFLs", html)  # the prong collar video
        for expected in ("No prerequisites", "prong collar", "$250 for 4", "A booklet", "8-12",
                         "Leash yielding", "check if you still need me"):
            self.assertIn(expected, body)

    def test_training_service_needs_a_blue_belt_recall_and_light_stims_only(self):
        html = page("/services/e-collar-training/")
        body = text(html)
        self.assertIn('href="/services/recall-white-belt-to-black-belt/"', html)
        self.assertIn("blue belt recall", body)
        self.assertIn("rayallen.com/e-collar-technologies-titanium-wings/", html)
        for expected in ("invisible leash", "ET-300 Mini", "EZ-900", "neutralization", "off-leash", "$200 for 4", "$433", "$30 each"):
            self.assertIn(expected, body)
        self.assertNotRegex(body, r"(?i)collar-dumb|collar-savvy|high stimulation|go up if|\d+%")
        self.assertIn("/services/e-collar-training/", page("/services/"))


class GroupClasses(unittest.TestCase):
    def test_credits_page_is_hidden(self):
        html = page("/credits/")
        self.assertIn('content="noindex, nofollow"', html)
        self.assertIn('id="k9-credits"', html)
        for name in ["sitemap.xml", "index.json"]:
            with open(os.path.join(PUBLIC, name), encoding="utf-8") as f:
                self.assertNotIn("/credits/", f.read(), name)
        self.assertNotIn('href="/credits/"', page("/"))

    def test_group_prices(self):
        self.assertIn("$270 for 10 visits", text(page("/group-classes/")))
        self.assertIn("$270 for 10 visits", text(page("/faq/pricing/")))

    def test_requirements_on_schedule_and_every_class(self):
        urls = ["/group-classes/"] + [u for u in re.findall(r'href="(/group-classes/[^"]+/)"', page("/group-classes/"))
                                      if u != "/group-classes/archive/"]
        self.assertGreaterEqual(len(urls), 3)
        for url in urls:
            body = text(page(url))
            self.assertIn("Requirements to join", body, url)
            self.assertIn("Observe 2 group lessons", body, url)

    def test_class_structure_on_schedule_and_every_class(self):
        urls = ["/group-classes/"] + [u for u in re.findall(r'href="(/group-classes/[^"]+/)"', page("/group-classes/"))
                                      if u != "/group-classes/archive/"]
        for url in urls:
            body = text(page(url))
            self.assertIn("Class structure", body, url)
            for line in ("5 minutes per warm-up", "10 minutes max", "10 minutes per task, per dog",
                         "optional", "Griz and Denali go last"):
                self.assertIn(line, body, url)

    def test_content_pages_band_by_section(self):
        # Every ## section of a content page gets its own band: black, then pine, in turns.
        for url in ("/services/recall-white-belt-to-black-belt/", "/about/", "/faq/pricing/"):
            bands = re.findall(r'<div class="k9-bleed k9-(on-black|on-pine)">\s*<h2', page(url))
            self.assertGreaterEqual(len(bands), 3, url)
            self.assertEqual(bands, [("on-black", "on-pine")[i % 2] for i in range(len(bands))], url)

    def test_class_page_bands(self):
        # Like the home page: a pine top, then from the class plan on, black and pine take turns.
        html = page("/group-classes/2026-12-18-recall/")
        bands = re.findall(r'<section class="k9-(on-pine|on-black)[ "]', html)
        self.assertEqual(bands[0], "on-pine")
        self.assertGreaterEqual(len(bands), 3)
        self.assertEqual(bands[1:], [("on-black", "on-pine")[i % 2] for i in range(len(bands) - 1)])
        first = html.split('<section class="k9-on-black')[1]
        self.assertIn("<h2", first.split("</section>")[0])

    def test_hotwash_is_optional(self):
        # Class pages after CLOCK aren't built in tests; check the template every plan copies.
        with open(os.path.join(ROOT, ".claude/skills/group-lesson/sections/hotwash.md"), encoding="utf-8") as f:
            self.assertIn("Hotwash (optional)", f.read())

    def test_schedule_in_main_menu_and_linked_from_group_lessons(self):
        self.assertIn('href="/group-classes/"', page("/"))
        self.assertIn('href="/group-classes/"', page("/archive/group-lessons/"))

    def test_upcoming_class_is_listed_before_its_date(self):
        url = "/group-classes/2026-12-11-recall/"
        self.assertIn(url, page("/group-classes/archive/"))
        body = text(page(url))
        self.assertIn("Friday, December 11, 2026 1pm", body)
        self.assertIn("google.com/maps?q=38.974978,-104.575311", page(url))
        for dog in ["denali", "donar", "artemis"]:
            self.assertIn(f'href="/training-records/{dog}/"', page(url))
            self.assertNotIn(url, [r[0] for r in record_rows(dog)])


    NEXT = "/group-classes/2026-12-18-recall/"

    def test_next_class_has_time_place_and_map(self):
        html = page(self.NEXT)
        self.assertIn(self.NEXT, page("/group-classes/"))
        when = html[html.index('class="k9-when '):html.index("</div>", html.index('class="k9-when '))]
        for fact in ("Friday, December 18, 2026", "1–2pm", "Free for the first 6 people, then $30", "Lambert Rd"):
            self.assertIn(fact, text(when))
        self.assertIn("1 dog at a time", text(html))
        self.assertIn("teams of 2", text(html))
        self.assertIn("google.com/maps?q=38.980255,-104.577887", html)
        self.assertRegex(html, r'<iframe[^>]+openstreetmap\.org/export/embed\.html\?bbox=[^"]*marker=38\.980255(,|%2c)-104\.577887')

    def test_sign_up_form_uses_the_blog_comments_api(self):
        html = page(self.NEXT)
        form = html[html.index('id="signupForm"'):html.index("</form>", html.index('id="signupForm"'))]
        for field in ("signupHandler", "signupDog"):
            self.assertRegex(form, rf'id="{field}"[^>]*maxlength="15"[^>]*required|id="{field}"[^>]*required[^>]*maxlength="15"')
        belts = re.search(r'<select[^>]*id="signupBelt"[^>]*>(.*?)</select>', form, re.S).group(1)
        self.assertEqual([text(o) for o in re.findall(r"<option[^>]*>(.*?)</option>", belts)],
                         ["White", "Blue", "Purple", "Brown", "Black"])
        self.assertRegex(belts, r"<option[^>]*selected[^>]*>White</option>")
        key = text(html[html.index('class="k9-belt-key"'):])
        for line in ("Does it on a cue, every time, with no distractions", "Bulletproof in the real world"):
            self.assertIn(line, key)
        self.assertIn("Recall belt", text(form))
        moods = re.search(r'<select[^>]*id="signupReactivity"[^>]*>(.*?)</select>', form, re.S).group(1)
        self.assertEqual([text(o) for o in re.findall(r"<option[^>]*>(.*?)</option>", moods)],
                         ["Too friendly", "Grumpy", "Dog hater", "People hater", "Not reactive"])
        self.assertRegex(moods, r"<option[^>]*selected[^>]*>Not reactive</option>")
        self.assertIn("appsync-api.us-east-2.amazonaws.com/graphql", html)
        self.assertIn("cf-turnstile", form)
        self.assertIn('id="signups"', html)
        self.assertIn("mustache", html)

    @staticmethod
    def class_rows(path):
        """(href, hidden) for each class in a schedule list."""
        html = page(path)
        ul = html[html.index('class="k9-records k9-classes"'):]
        ul = ul[:ul.index("</ul>")]
        return [(re.search(r'href="([^"]+)"', li).group(1), " hidden" in li.split(">", 1)[0])
                for li in re.findall(r"<li[^>]*>.*?</li>", ul, re.S)]

    def test_schedule_shows_only_upcoming_classes(self):
        # CLOCK is Dec 17: Dec 11 is past, Dec 18 is upcoming.
        rows = dict(self.class_rows("/group-classes/"))
        self.assertFalse(rows["/group-classes/2026-12-18-recall/"])
        self.assertTrue(rows["/group-classes/2026-12-11-recall/"])

    def test_archive_shows_only_past_classes(self):
        rows = dict(self.class_rows("/group-classes/archive/"))
        self.assertFalse(rows["/group-classes/2026-12-11-recall/"])
        self.assertTrue(rows["/group-classes/2026-12-18-recall/"])

    def test_schedule_and_archive_link_each_other(self):
        self.assertIn('href="/group-classes/archive/"', page("/group-classes/"))
        self.assertIn('href="/group-classes/"', page("/group-classes/archive/"))

    def test_archive_is_not_a_class(self):
        hrefs = [h for h, _ in self.class_rows("/group-classes/")]
        self.assertNotIn("/group-classes/archive/", hrefs)

    def test_past_classes_keep_the_list_but_not_the_form(self):
        html = page("/group-classes/2026-12-11-recall/")
        self.assertNotIn('id="signupForm"', html)



class Testimonials(unittest.TestCase):
    def test_google_reviews_link_and_qr(self):
        html = page("/testimonials/")
        self.assertIn('href="https://g.page/r/CTvtm8mzbKl-EBM/review"', html)
        self.assertIn('src="/images/google-review-qr.png"', html)
        self.assertIn("Google reviews", text(html))
        self.assertIn('href="https://www.google.com/maps?cid=9126945639280405819"', html)
        self.assertNotIn("PLACEHOLDER", html)


class NoOldLinks(unittest.TestCase):
    def test_live_pages_do_not_link_to_archived_services(self):
        bad = set()
        for root, _, files in os.walk(PUBLIC):
            rel = os.path.relpath(root, PUBLIC)
            if rel.startswith("archive"):
                continue
            for name in files:
                if name.endswith(".html"):
                    with open(os.path.join(root, name), encoding="utf-8") as f:
                        html = f.read()
                    if 'http-equiv="refresh"' in html:
                        continue  # alias redirects
                    for href in re.findall(r'href="(/archive/[^"]+)"', html):
                        bad.add((rel, href))
        self.assertEqual(bad, set())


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
