# caninecommunication

## What this is

The business/booking site of K9-Communication LLC, companion to the Blog at griz.sh. Same person and brand, but professional and conversion-focused: services, payments, appointment scheduling, and a client list. The Blog is the casual, content-focused side — this site doesn't replace it.

## Glossary

**Blog** — K9-Communication LLC's Blog at griz.sh, live since 2026-11-22 from its own repo (`Ditmanson/k9-blog`, with its own glossary). Replaced the old "Canine Communication with Griz" site without carrying its posts over. No chat agent of its own.
_Avoid_: Griz's training blog

**Cross-site agent** — This site's chat agent. Answers from three sources: this site's own content, the Blog's public `index.json`, and the custom-responses data directory.

**Custom-responses data directory** — A local, hand-editable data directory holding canned Q&A the site owner can add to directly, searched by the cross-site agent alongside real page content. Format decided when the agent is built.

**Client record** — A DynamoDB row for one client/lead: name, email, consent timestamp, appointment history. Written by the client-capture form.

**Booking** — Clients text, call, or email the owner; the owner confirms by hand. No online booking, no prices on the Book page. The Book page shows weekly availability from `data/schedule.yaml`, then the phone consult and how a plan is made (`/services/in-home-consult/` redirects there).

**Service** — One bookable unit of training (e.g. Recall: White Belt to Black Belt). Some build on others and list the services they require.

**Food and play / Escape and avoidance** — The two training methods, layered in every service. Each has a method page at its old service URL (`/services/food-and-play-training/`, `/services/escape-and-avoidance-training/`): no duration or requirements, off the services list, and the place the site links to for either method. The Blog has the casual versions.

**Dog record** — One dated training session of the owner's dogs (Griz, Denali), in `content/training-records/records/`, tagged `dogs: [griz, denali]`. Listed newest first on each dog's page with the dog's age that day. A video appears in only one record per dog.
_Avoid_: Post, blog entry

**Archive** — `/archive/`: retired service pages kept for reference. Unlisted (noindex, out of sitemap and chat index) and linked from nowhere on the site.
_Avoid_: Class, package, day

**Belt** — A dog's level in one skill, graded like martial arts belts: white (knows nothing), blue (does it on a cue every time, distraction free), purple (bulletproofed in the real world, under distractions; the lesson plans' goal), brown (finish work), black (brown plus a competition title). Moving up: luring and reward, then training under stress with leash pressure and reward (white to blue); leash pressure around distractions, rewarding attention (blue to purple); finish work, then back to the real world (purple to brown); find a trial and train to its criteria (brown to black). Exceptions: Stay's brown is the position in motion (out of a heel or another command), not finish work; Fetch uses chase instead of luring and force fetching instead of leash pressure, and at purple fetch becomes a real-world reward; Tracking and trailing use no leash pressure and are graded by distance, age, and SARDOC tests. Each skill's ladder is its service page (`<skill>-white-belt-to-black-belt`, front matter `ladder: true`), indexed at /belts/. The Blog no longer carries the series.
_Avoid_: Level, grade

**Obedience Fundamentals** — An example full build: Master the Leash, then Bulletproof Recall, then a Capstone. A guideline that gets customized per client, not a requirement. Formerly Fundamentals Bootcamp.
_Avoid_: Bootcamp, program

**Capstone** — A custom goal recorded as a training record. Not a bookable service; its page stays at `/services/capstone/` for linking, off the services list.

**Phone Consult** — The free entry step every new client starts with. Checks fit, gives general advice and an estimate, and picks a lesson plan. Replaced the In-Home Consult and its $30 deposit (Dec 2026).
_Avoid_: In-Home Consult, Video Consult, Day 0, Behavior Consult, evaluation

**Lesson plan** — A priced package of private lessons for one behavior: a $100 first lesson (60-90 minutes, with a physical handbook), then $50 lessons that each include evaluation, the lesson, and homework. Recall: White Belt to Black Belt is $300 for 5; Stay in Sit, Down, Stand, and Place and Fetch (both White Belt to Black Belt) are $200 for 3. Heeling is $300 for 5; Tracking and Trailing are $250 for 4. After the plan, lessons on that behavior are $30.
_Avoid_: Package deal, bootcamp

**Stimulus** — Whatever a client's dog struggles to behave around: a place (the daily walk) or an event (people coming over). Every plan is built around one or more.
_Avoid_: Trigger (reserved for the Behavior Modification decision-making process), distraction

**Threshold** — How close a dog can get to a stimulus while still behaving appropriately. Training moves it.

**Plan** — Written by the owner at the first lesson and approved by the client before training starts: the stimulus, the threshold, the method (food and play, escape and avoidance, or both layered), and the sessions.

**Returning client** — Someone who has completed a first lesson and can book any service whose requirements they meet.
_Avoid_: Member, existing customer

**Service area** — Colorado Springs, Fountain, Pueblo, Hanover, Woodland Park, Falcon, Ellicott, Yoder, Calhan, and surrounding areas (`serviceAreas` in hugo.yaml). Replaces the old home/travel county split; no mileage fee is published.
_Avoid_: Home area, travel area

**Client community** — The owner's Discord server, for clients and people the owner chooses to invite. Joined through an unlisted invite page, not linked publicly.
_Avoid_: Club, chat, Discord channel

## Status

Frontend framework not yet chosen. See the ADR in `docs/adr/` once it exists (Hugo vs. Next.js/Amplify, informed by a look-and-feel PoC) before assuming either.
