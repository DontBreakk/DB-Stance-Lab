# DB Stance Lab

**A car workshop for GTA VI story saves.** Pick a car from your garage, see it in 3D, change its wheels, stance, paint
and body, sign a work order, and send it back to your console.

`V1.0.1` · Windows · PS5 (through GarlicSaves and a paired PS5) · Xbox Series (cloud saves or files, experimental) · PC-port save files

[Releases](https://github.com/DontBreakk/DB-Stance-Lab/releases) · [Report a problem](https://github.com/DontBreakk/DB-Stance-Lab/issues/new) · [About this Project](ABOUT.md)

> Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
>
> DB Stance Lab is a modified version of Save Garage, not the official one, and is not made, checked or supported by
> NotHGM.

![The boot terminal](docs/screenshots/terminal.png)

## Features

### Garage
Every garage you own, with its cars as cards: plate, where it's parked, registered or not, and how many parts it has.
Empty spaces take a new car, and unowned garages can be added through a work order.

**Car actions:** Modify, Rename (the phone name from the game's own word lists, and the plate), Replace, Duplicate
into another garage, Remove, Share, and Import shared cars.

![Garage](docs/screenshots/garage.png)

### Modify, in 3D
The car is drawn from the high-quality model pack with its own parts, paint zones, liveries and wheel fitment, and it
updates as you pick.

- **Wheels:** 527 rims in categories (OEM, Street, Sport, Muscle, Classic, Off-road, Truck, Lowrider, Donk, Luxury),
  each with its own picture. Front and rear can differ, tyres and sizing per axle, and the wheel paint per rim zone.
- **Stance:** Static, Air Lift or Air cups, ride height, camber and track width, all the game's own options in its own
  steps, written to the save.
- **Respray:** colours and materials per part. Drag the body, trunk, doors, fenders or roof onto a colour card, with
  every finish (metallic, matte, chrome, anodized, carbon and more).
- **Body and Vinyl:** the car's mod parts and liveries.
- **Lighting:** headlight and tail light tints (smoked, clear and colours), shown on the car in 3D.

![Wheels](docs/screenshots/wheels.png)
![Stance](docs/screenshots/stance.png)
![Respray](docs/screenshots/respray.png)

### Work orders
Each change goes on a clipboard per car. Cross a line out to drop it, then sign. Signing writes the save and sends it to
the PS5, or saves it into the file you opened (see [Send your edits to the game](#send-your-edits-to-the-game)).

### Xbox and PC saves (experimental)
**Xbox cloud saves:** on the terminal, **Xbox? Sign in with the Xbox app**. Stance Lab uses the Xbox app's own sign-in
on this PC: check the account, download your GTA VI cloud saves (kept as a backup), open them, edit, then **Send to
Xbox**. A fresh backup is downloaded before every send, and **Restore backup** puts it back. Close the game on the Xbox
first. Windows and the Xbox app needed.

**Save files:** open an Xbox Series save (a file, the folder a cloud-save download makes, or a zip), a VIctory, Whiplash
or PC-port save, or a decrypted PS5 save. Edit it like any other, then **Export for Xbox** from the Save chip.

Either Xbox way needs the game's key file once, downloaded from GitHub when you open the saves.

![Xbox or PC save (illustration)](docs/screenshots/xbox.png)

### Calibrate visuals (developer mode)
With a `devtools` folder next to the app (the Dev Tools zip, or this repo), the Settings button shows: turn on
Developer mode there. Calibrate lines the 3D
view up with your own in-game photos: the photo's camera is solved from points on the body, so the editor renders
through the same lens. Ride height, wheel offset and tyre rules are tuned there without touching any save.

![Calibrate](docs/screenshots/calibrate.png)

### Also
- **Announcements:** a new release on the GitHub page, or a note in `announcements.json` there, shows as a banner at
  the top of the app.
- **Report a problem** opens a new GitHub issue with the app version filled in.
- **Wheel pictures** are made once at the first start and kept in the browser.

### Send your edits to the game
1. **Modify** a car, make your changes, then **Confirm to work order**. A note shows how many work orders are pending.

   ![Work orders pending](docs/screenshots/work-order-pending.png)

2. Click the note to open the work order. Check each line, and cross out with **X** anything you don't want.
3. **Sign here.** With more than one car, each work order is signed in turn; the last signature sends them all.

   ![Work order](docs/screenshots/work-order.png)

4. Keep the PS5 on Settings > System > Data Transfer. When the work order asks, press the PS5's power button once,
   briefly. That starts the transfer.
5. Wait for **Sent to the PS5** and the **APPROVED** stamp. Keep Stance Lab and the PS5 on until then.
6. On the PS5, then delete your save data and enter the 'Transfer Data' section of your System Settings.
7. When complete, open the game as normal. Your edited save will be replacing your original.

For an opened file (Xbox, PC or a decrypted PS5 save), signing saves the file instead: send it with **Send to Xbox** or
**Export** from the Save chip.

### First PS5 run
1. **Sign in** to GarlicSaves (the terminal shows a code to enter on their page).
2. **Pair the PS5:** on the PS5, open Settings > System > Data Transfer, and keep it on the same network.
3. **Download**, then pick a save slot. Press the PS5's power button once, briefly, when asked.

### Send your edits to the game
1. **Modify** a car, make your changes, then **Confirm to work order**. A note shows how many work orders are pending.

   ![Work orders pending](docs/screenshots/work-order-pending.png)

2. Click the note to open the work order. Check each line, and cross out with **X** anything you don't want.
3. **Sign here.** With more than one car, each work order is signed in turn; the last signature asks where the save is
   going: **PS5**, **Xbox** or **PC** (the one matching your save is highlighted).

   ![Work order](docs/screenshots/work-order.png)

**PS5:** the send starts at once, and the box shows what to do on the console:
1. Delete the GTA VI save you're replacing (the slot named in the box).
2. Go to Settings > System > Data Transfer and choose **Continue**.
3. When asked, press the PS5's power button once, briefly. That starts the transfer.
4. Wait for **Sent to the PS5** and the **APPROVED** stamp, then start GTA VI and load the slot you edited (not the Autosave).

**Xbox or PC:** choose where to save the file; Stance Lab builds it there. The first time, it needs the game's key file:
**Download** gets it from the GTA-6-Save-decrypt project on GitHub (alfizari) and checks it, or **Load file…** uses a copy
you already have. It's kept for next time.

Xbox cloud saves skip the question: send them with **Send to Xbox** from the Save chip.

## For developers

**Dev Tools** (`DB-Stance-Lab-V1.0.1-DevTools.zip`, unzip into the app folder; `devtools\` in this repo): drag and drop
tools, Node.js needed for the model ones. Its `devtools` folder also turns on the app's Settings button.

| Tool | What it does |
|---|---|
| Compress models | Drop `.glb` files on it: compressed in place, originals kept (for your own models in `Saves\mm-hq-extra`) |
| Add models to the pack | Drop new or changed models, lists or folders on it: compressed into `models.zip` and listed (backup first) |
| Check the model pack | Every model reads and every texture it names is there |
| Rebuild the pack from mm-hq.zip | The whole slim pack again from the full one |
| Convert OBJ rims | Rim `.obj` exports into rim models in `Saves\mm-hq-extra` |
| Start a test copy | A second copy on port 7301 with its own `Saves-test` folder |
| Build the release (repo only) | `dist\` gets the app and Dev Tools zips (`tools/make_release.py`) |

| Path | What it is |
|---|---|
| `engine/` | The local service (Python): the save, the garage, GarlicSaves, PS5 transfer, Xbox and PC formats |
| `ui/` | The page: `stance.js` (shell), `modify.js`, `viewer3d.js`, `hq.js`, `calib.js`, `workorder.js` |
| `vendor/poc/` | PS5 Data Transfer (GarlicTransfer) |
| `tools/` | `slimpack.py` (model pack), `make_release.py`, `obj2rim.py` |
| `project.json` | The GitHub page (announcements, problem reports) and `models_url`, where the app downloads `models.zip` from (empty: the latest release's `models.zip`) |
| `ABOUT.md` | The app's About this Project text |

From the repo, `run-stance-lab.bat` runs the app with its own `.venv`. Settings: `STANCELAB_PORT`, `STANCELAB_DATA`
(the Saves folder), `STANCELAB_MODELS` (another model pack).

## Licence and credits

GNU GPL v3 with the additional terms in [NOTICE](NOTICE); see [LICENSE](LICENSE) and
[ENGINE-CREDITS.md](ENGINE-CREDITS.md). Built on Save Garage by NotHGM, GarlicTransfer by earthonion, and the Garage
Development Build with expcodes' Car Editor Studio viewer. The 3D view uses three.js and meshoptimizer (MIT). GTA VI and
its assets belong to Rockstar Games / Take-Two Interactive; this is a fan-made tool, not made, approved or endorsed by
them.
