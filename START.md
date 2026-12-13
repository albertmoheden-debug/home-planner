# START: set up Home Planner (for the AI)

The person said something like *"Install Home Planner from <link>"* or *"Read START.md and
set everything up"*. You are the AI in their chat client (Claude Code, Claude Desktop or
Codex) on **Windows**. Follow these steps in order. Tell them in one or two plain sentences
what you are about to do before each step that installs something, and wait for their OK
before installing programs.

The person does not need to know Blender. They will look, choose and move things. You
build things through the chat. **Setup takes a while, so it runs in the background while
you gather what you need for their house** (step 2). Nobody waits for nothing.

## 0. Rules first

Read [prompts/AI_RULES.md](prompts/AI_RULES.md) and follow it for the rest of the session.

## 1. Get the Home Planner folder

Skip this when you are already in it (this file is next to `tools\setup.ps1`).

The folder goes to `%USERPROFILE%\Home Planner\home-planner`. The repository
`https://github.com/albertmoheden-debug/home-planner` is public: no sign-in is needed. Use the
first that works:

1. **Git**, if `git` exists: `git clone https://github.com/albertmoheden-debug/home-planner.git "$env:USERPROFILE\Home Planner\home-planner"`
2. **The ZIP**, without Git:

```powershell
$dir = "$env:USERPROFILE\Home Planner"
New-Item -ItemType Directory -Force $dir | Out-Null
Invoke-WebRequest "https://github.com/albertmoheden-debug/home-planner/archive/refs/heads/main.zip" -OutFile "$dir\home-planner.zip"
Expand-Archive "$dir\home-planner.zip" $dir -Force
Rename-Item "$dir\home-planner-main" "home-planner"
Remove-Item "$dir\home-planner.zip"
```

Then work in that folder and read on from step 0 there.

## 2. Install everything in the background, and gather meanwhile

First see which Blender the script would use, and tell the person in one sentence. It gets two
add-ons and some preferences (below). If they have a Blender they care about, ask which one to
use and pass `-BlenderPath`. If they have no Blender, offer `-PortableBlender` (a 425 MB
download, no administrator rights):

```powershell
powershell -ExecutionPolicy Bypass -File tools\setup.ps1 -ListBlender
```

Then start setup **in the background** from this folder, with the summary written to a file
(in Claude Code: run it as a background command; elsewhere: `Start-Process` with
`-WindowStyle Hidden`):

```powershell
powershell -ExecutionPolicy Bypass -File tools\setup.ps1 -Client claude-code -SummaryPath "$env:USERPROFILE\Home Planner\setup-summary.json"
```

**While it runs**, start the checklist and gather one thing at a time: see
[prompts/onboarding.md](prompts/onboarding.md). Check the summary file now and then. It has
`"done": true` when setup is finished, or `"failed"` and `"step"` when it stopped: then fix
that one thing (below) and start it again.

| Parameter | When to use it |
|---|---|
| `-Client claude-code` | for Claude Code. The script registers the MCP server itself. |
| `-Client codex` / `-Client claude-desktop` | prints a config snippet. Show it to the person, and add it to their config only with their OK. |
| `-PortableBlender` | downloads Blender 5.3 from blender.org as a zip (about 425 MB, checksum checked) to `%USERPROFILE%\Home Planner\Blender`. No installer and no administrator rights. Good when they have no Blender, or want one just for Home Planner. Ask first: it is a big download. |
| `-InstallMissing` | lets the script install Blender or Python with winget. Ask first: Windows asks for administrator rights (a UAC prompt) to install Blender. `-PortableBlender` avoids that. |
| `-Port 9877` | default. Use another port if something else uses 9877 (the Sweet Home 3D MCP plugin does). |
| `-BlenderPath <exe>` | use this Blender instead of the first one found. |

What the script sets up, and what you can check if a step fails:

1. **Blender 5.1 or newer** (5.3 is tested). Git is not needed.
2. **Blender Lab MCP server** (`blmcp`): the source archive of a pinned commit from
   projects.blender.org/lab/blender_mcp (checksum checked), in
   `%USERPROFILE%\Home Planner\tools\blender-mcp-source\.venv`. It uses Blender's own Python, so run setup again after upgrading or moving Blender.
3. **Blender Lab MCP add-on:** the pinned v1.0.0 release zip (checksum checked), installed
   as if from Blender's extension repository `https://lab.blender.org/`. It starts with
   Blender and listens on the port.
4. **Blender preferences:** *Allow Online Access* on (the MCP add-on will not start without
   it; it only listens on this computer), the MCP port, and MCP starting with Blender.
5. **Home Planner add-on:** built from `addon/home_planner` and installed as an extension.
6. **Chat client:** two MCP connections are registered, `blender-1` (the port, first Blender
   window) and `blender-2` (the next port, a second window). With
   Claude Code: if the summary's `client` says **NOT DONE**, the `claude` command was not
   found. Run the command the summary prints in a terminal where `claude` works, or ask the
   person to.
7. **Check:** Blender loads `bl_ext.user_default.home_planner.api` headless.

The script prints a JSON summary at the end (and writes it to `-SummaryPath`). If it stops,
read `failed` and `step`, fix that one thing (often a missing program or no network), and run
it again. It is safe to run again.

## 3. Restart and connect

When setup is done, finish the question you are on, then:

1. Ask the person to **restart the chat client**, so it loads the `blender-1` and `blender-2` connections. The
   checklist in their house folder keeps what you gathered: after the restart, read it first
   and go on from there.
2. Ask them to **open Blender**.
3. Test the connection with `execute_blender_code`:

```python
import bpy
import bl_ext.user_default.home_planner.api as hp
result = {"blender": bpy.app.version_string, "commands": len(hp.COMMANDS)}
```

If the connection fails:

- **Online access is off.** The MCP add-on refuses to start without it. In Blender:
  Edit > Preferences > System > Network, tick *Allow Online Access*, then restart Blender.
  (Setup turns it on; this happens when the preferences were reset.)
- **Blender is not open.** Ask them to open it.
- **Blender was upgraded or moved since setup.** Run setup again.
- **The add-on is disabled.** In Blender, Edit > Preferences > Add-ons > MCP, then
  *Start*.
- **Another Blender is open.** The first window takes the port and a second one the next port
  (the panel shows which). Use `blender-2` for the second, and check `hp.connection()`.

## 4. Show them around (2 minutes)

1. In the 3D view, press **N** and click the **Home Planner** tab on the right edge.
2. Tell them the one idea: **the panel follows what they click.** At the top, *Fast* /
   *Materials* switch how the view looks, and *Render with Cycles* makes a finished picture
   (slow). Below it, one section shows what is chosen:
   - **Nothing chosen: Whole house.** Floor, walls and ceiling for the whole house, plaster
     on the walls, and the rooms: click one to choose it.
   - **A room** (click its floor, or the room in the Outliner): its floor, walls, ceiling,
     trim and camera.
   - **A piece of furniture:** drag the arrows on the floor (red and green slide it, the white
     dot moves it freely, the blue ring turns it). On a chair of a group: *Whole group* or
     *Just this part*. The panel says if it hits something.
   - **A picture wall or another choice:** its options.
   - **Focus** shows only what is chosen (other rooms, ceilings and roofs hidden); *Back*
     returns. *Whole house* at the top of the section goes back to the house.
   - Doors, windows, kitchens, wardrobes and trim get their own section with *Edit…*.
   - **A door someone modelled** (a wardrobe door, the front door): an *Open* slider.

   *Render with Cycles* measures the light itself; *Render brightness* under it makes the
   picture brighter or darker.

   Then the fixed sections: *Sky* (a real sky; turn the sun through a window), *Cameras*
   (views that are not a room's own; click a camera again to look around), and folded:
   *Variants* (every choice in the house), *Measure* (cm between two points) and *Show and
   Hide* (rooms, kinds of things, a simpler Outliner).
3. Optionally, open the example house so they can try the panel. Use the Blender from the
   summary's `blender_command`:
   `& "<blender.exe>" -b --factory-startup --python examples\build_example_house.py`, then
   `& "<blender.exe>" examples\example_house.blend`.

## 5. Their own house

Build from what the checklist gathered, and tick it off as you go. If they already have a
Blender file of their home, use
[prompts/recipe-existing-house.md](prompts/recipe-existing-house.md) instead of starting
over. Otherwise:

1. The house folder (made in step 2) is **outside this repository**, for example
   `Documents\Home Planner\My House`, with `plans\`, `photos\` and `renders\`.
   Their floor plan, photos and .blend never go into the repository.
2. Start the house file there with `hp.new_house(r"...\My House\My House.blend")`.
3. Follow [prompts/recipe-floorplan-to-walls.md](prompts/recipe-floorplan-to-walls.md):
   - floor plan as background
   - scale from a room dimension that agrees with the others, or one known measurement
   - walls and rooms
   - doors, windows and open passages
   - their control measurement of two walls
   - a check picture of the walls over the plan
   - cameras
4. Then furniture: [prompts/recipe-real-products.md](prompts/recipe-real-products.md).
   Real models from IKEA and other makers go to their own computer only.
5. Colours and floors per room: [prompts/recipe-colors-and-surfaces.md](prompts/recipe-colors-and-surfaces.md).
6. Furniture with no maker's model, from their photos:
   [prompts/recipe-model-from-photo.md](prompts/recipe-model-from-photo.md). Their own pictures:
   [prompts/recipe-picture-from-photo.md](prompts/recipe-picture-from-photo.md).

## 6. Feedback

When something is confusing or breaks, help them write it down. Use the GitHub issue form
*"Where did you get stuck?"*, or the file [docs/FEEDBACK.md](docs/FEEDBACK.md) if they do
not use GitHub. Short and honest is best.
