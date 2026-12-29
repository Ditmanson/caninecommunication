---
title: "{title}"
# date is the class day; publishDate lets it go live before then.
date: {yyyy-mm-dd}T{hh:mm}:00{-07:00 Nov-Mar, -06:00 Mar-Nov}
publishDate: {today}
time: "{time as given, e.g. 2pm}"
location: "{location}"
pin: "{lat,lon}"
# Dogs at the class: owner's dogs always; add client dogs (their training-records slug) when they come.
attending: [griz, denali]
behavior: "{from a section's behavior:, else omit}"
summary: "{1 sentence: what we do and where}"
---

{1-3 sentence intro in the owner's voice.}

- **Handler:** you. You hold your dog's line, give the cues, and praise at the end.
{each section's terms:, in order; drop this whole list if no section has terms}

**Bring:** food, toys, leashes{, then the sections' bring: extras, e.g. ", and a tracking collar or harness (not a prong). No tracking gear? Borrow my harness or agitation collar."}.

## Class plan

{{< flow >}}
{1. <flow:> of each section, in order}
{{< /flow >}}

{{< class-diagram "legend" >}}

{sections, in order, {n} = position}

{core-values.md, verbatim}
