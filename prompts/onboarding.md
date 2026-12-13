# Onboarding: gather while setup installs

Setup runs in the background for several minutes. Use that time: ask for what their house
needs, **one thing at a time**, and keep a checklist so nothing is lost when the chat client
restarts. Nothing here needs Blender: you only save files and write notes.

## 1. The house folder and the checklist

Ask what to call their home (a street name is fine), then make the folder **outside the
Home Planner folder** and copy the checklist into it:

```powershell
$h = "$env:USERPROFILE\Documents\Home Planner\Storgatan 5"
New-Item -ItemType Directory -Force "$h\plans", "$h\photos", "$h\renders" | Out-Null
Copy-Item "prompts\checklist-template.md" "$h\checklist.md"
```

Keep `checklist.md` current: `[x]` done, `[~]` running, `[ ]` waiting, and a short note on
each line (file names, sizes, answers). Show it to the person when a step is done, as a short
list, not the whole file. After a restart, read it first and go on from the first open line.

## 2. Ask one thing at a time

In this order; skip what does not apply, and accept "later" for anything. Each answer goes into
the checklist before you ask the next. Short questions, plain words, no Blender words.

1. **Do they already have a Blender file of their home?** If yes, ask where it is, note it,
   and skip to 6 (it is adopted later with recipe-existing-house.md).
2. **The floor plan:** an image or a PDF from the estate agent or the builder. Save it as
   `plans\floor-plan.png` (a PDF: ask for a screenshot or export one page at high resolution).
   Look at it: does it have dimension lines (printed room sizes)? Note it.
3. **Measurements:** if the plan has no dimension lines, ask for **one long length** they
   know, inside wall to wall. Either way, ask for **two control measurements** with a tape
   measure later, one in each direction (note them as waiting if they cannot measure now).
4. **Heights:** ceiling height, and windows or doors that matter (a low window behind the
   sofa, a high front door). Rough is fine; note what is a guess.
5. **The rooms that matter most:** which two or three rooms to do first, and what they want
   to find out (does a sofa fit, which colour, where the desk goes).
6. **Furniture:** in those rooms, what stays and what they are thinking of buying. For each:
   - a product link (IKEA or another maker): note the link;
   - no link, but it matters how it looks: a photo from the front and from the front left,
     plus width, depth and height; save in `photos\` (it becomes a model from a photo);
   - otherwise only the size: it becomes a labelled box.
7. **Colours and floors:** per room, the paint code (NCS or the code on the tin), a
   description, or a photo; floor type. A wallpaper: a straight photo of one pattern repeat
   with a folding rule or an A4 sheet next to it.
8. **Pictures on the walls** (optional): a straight photo of each, with its size or an A4
   sheet next to it.

Do not ask for everything at once and do not insist: three or four answers are enough to
start. When setup is done, finish the question you are on and go on with START.md step 3.

## 3. Private

The plan, the photos and the house file stay in the house folder. Never copy them into the
Home Planner folder, never upload them anywhere, and say so if they ask.
