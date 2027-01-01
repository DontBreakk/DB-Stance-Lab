# DB Stance Lab

**A car workshop for GTA VI story saves.** Pick a car from your garage, see it in 3D, change its wheels, stance, paint
and body, sign a work order, and send it back to your console.

`V1.0.4` · Windows · PS5 · Xbox Series (experimental) · PC-port save files

[Download](https://github.com/DontBreakk/DB-Stance-Lab/releases/latest) · [What's new](CHANGELOG.md) · [Report a problem](https://github.com/DontBreakk/DB-Stance-Lab/issues/new) · [About this project](ABOUT.md)

> Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
>
> DB Stance Lab is a modified version of Save Garage, not the official one, and is not made, checked or supported by
> NotHGM.

## Contents

1. [Install and first start](#1-install-and-first-start)
2. [Open your save](#2-open-your-save)
3. [Edit a car](#3-edit-a-car)
4. [Send your edits to the game](#4-send-your-edits-to-the-game)
5. [Settings](#5-settings)
6. [Update to a new version](#6-update-to-a-new-version)
7. [If something goes wrong](#7-if-something-goes-wrong)
8. [How accurate is it?](#8-how-accurate-is-it)
9. [Features](#9-features)
10. [For developers](#10-for-developers)

---

## 1. Install and first start

You need Windows, about 2 GB of free space and an internet connection. Nothing else has to be installed.

1. **Download** `DB-Stance-Lab-V1.0.4-Windows.zip` from the
   [latest release](https://github.com/DontBreakk/DB-Stance-Lab/releases/latest). You don't need the other files there.
2. **Extract it.** Right-click the zip, choose **Extract All**, and pick a folder such as Documents or Desktop.
   Don't start the app from inside the zip, and don't put it in Program Files.
3. **Start it.** Open the extracted folder and double-click **Start DB Stance Lab.bat**. The app opens in your browser.
   - If Windows warns about the file, choose **More info**, then **Run anyway**.
   - If Windows asks about your network, allow it. The PS5 connection needs it.
4. **Wait for the car models.** The first time, the app downloads them by itself (about 1 GB) and puts them in the right
   place. You don't have to unzip or move anything. You can press **Pause**, or close the app and go on later.

Keep the black window open while you use the app. Close it to quit.

![The boot terminal](docs/screenshots/terminal.png)

Your folder then looks like this:

| File or folder | What it is |
|---|---|
| `Start DB Stance Lab.bat` | Starts the app |
| `models.zip` | The car models, downloaded by the app. Leave it zipped |
| `Saves` | Your sign-in, downloaded saves and backups. Keep this one |
| `app` | The app itself |

## 2. Open your save

### PS5

1. **Sign in** to GarlicSaves. The terminal shows a code to enter on their page.
2. **Pair the PS5.** On the PS5, open Settings > System > Data Transfer. Keep it on the same network as your PC.
3. Choose **Download**, and press the PS5's power button once, briefly, when asked.
4. Pick the save slot you want to edit.

### Xbox cloud saves (experimental)

1. Close the game on the Xbox.
2. On the terminal, choose **Xbox? Sign in with the Xbox app**. This needs the Xbox app on your PC.
3. Check the account, then download your GTA VI cloud saves. The download is kept as a backup.

### Save files from Xbox or PC (experimental)

Choose **Open a save file** and pick an Xbox Series save (a file, a folder or a zip), a VIctory, Whiplash or PC-port save,
or a decrypted PS5 save.

Xbox and PC saves need the game's key file once. **Download** gets it from the GTA-6-Save-decrypt project on GitHub
(alfizari) and checks it, or **Load file…** uses a copy you already have.

![Xbox or PC save (illustration)](docs/screenshots/xbox.png)

## 3. Edit a car

1. In the garage, click **Modify** on a car.
2. Pick a tab: Wheels, Stance, Tuning, Respray, Body or Vinyl. The car changes as you pick.
3. For wheels and stance, click a rim, a tire or the suspension on the car and drag its arrows.
4. Press **Confirm to work order**. A note shows how many work orders are waiting.

| Key or click | What it does |
|---|---|
| Click a door, hood or trunk | Opens it |
| O | Opens or closes all of them |
| U | Shows the car from below |
| T | Turns the wheels |
| S | See-through: shows the suspension (Stance) |
| ? button | Opens the short guide again |

![Garage](docs/screenshots/garage.png)
![Stance](docs/screenshots/stance.png)

## 4. Send your edits to the game

1. Click the note to open the work order. Cross out anything you don't want with **X**.
2. **Sign here.** With more than one car, you sign each work order in turn.
3. Choose where the save goes: **PS5**, **Xbox** or **PC**. The one that matches your save is highlighted.

![Work orders pending](docs/screenshots/work-order-pending.png)
![Work order](docs/screenshots/work-order.png)

**PS5:** the send starts at once, and the box shows each step.
1. On the PS5, delete the GTA VI save you are replacing (the slot named in the box).
2. Go to Settings > System > Data Transfer and choose **Continue**.
3. When asked, press the PS5's power button once, briefly.
4. Wait for **Sent to the PS5**, then start GTA VI and load the slot you edited, not the Autosave.

**Xbox or PC file:** choose where to save the file, and Stance Lab builds it there.

**Xbox cloud:** open the Save chip and choose **Send to Xbox**. A fresh backup is made before every send, and
**Restore backup** puts it back.

## 5. Settings

The **Settings** button is in the top bar.

| Option | What it does |
|---|---|
| Wheel and stance controls | **3D handles:** click a part and drag its arrows. **Legacy controls:** the older sliders and buttons |
| In-game shop images (experimental) | The game's own shop pictures on wheels and tires |
| Workshop scenery (experimental) | Puts the car in a small workshop with a working lift |

## 6. Update to a new version

1. Download and extract the new version to a **new folder**.
2. Copy your old **Saves** folder into it.
3. Start the new version.

**Coming from V1.0.3 or older:** leave the old `models.zip` behind. V1.0.4 needs the new one and downloads it by itself.
The community pack (mm-hq) doesn't work any more either.

## 7. If something goes wrong

| What you see | What to do |
|---|---|
| "Stance Lab's app folder is not here" | It was started from inside the zip. Extract the zip first |
| The model download stops | It tries again by itself. If it gives up, press **Try again**: it goes on where it stopped |
| Mega's download limit is reached | Wait a few hours, then press **Try again** |
| The download doesn't work at all | Press **Open the link in the browser**, move `models.zip` next to the start file without unzipping it, then press **Check again** |
| New car models required | Your `models.zip` is from an older version. Press **Download** |
| The page says the engine is not running | The black window was closed. Start the app again |
| The PS5 is not found | Use the same network for both, and keep Data Transfer open on the PS5 |

Anything else: **Report a problem** in the top bar opens a GitHub issue with the app version filled in.

## 8. How accurate is it?

The 3D view uses measurements taken from the running game, and some values are calculated from those. **It may not always
match the game exactly.** Options marked untested or experimental have not been confirmed in the game on that car.

If something looks different in game, please report it with:
- the car and the option you picked,
- a picture from the game, and one from the 3D view.

Keep a backup of your save before you send an edited one.

## 9. Features

- **Garage:** every garage you own, with its cars as cards. Modify, Rename, Replace, Duplicate, Remove, Share and Import.
- **Wheels:** rims in categories with pictures, front and rear apart, tires, sizing, and paint per part of the rim.
- **Stance:** Static, Air Lift or Air cups, ride height, camber, track width and steering angle, in the game's own steps.
- **Tuning:** engine, transmission, boost, turbos and superchargers, tire grip, and RWD, AWD or FWD (experimental, cars only).
- **Respray:** colors and finishes per part, down to trim, engine bay, chassis, interior and textiles.
- **Body and Vinyl:** mod parts, props, cargo, racks, liveries, stickers, window graphics and badges.
- **Plates:** click a plate on the car to change its text, design and frame.
- **Lights:** headlight, tail light and indicator tints.
- **Share codes:** SGV2 vehicle codes, compatible with Save Garage.
- **Announcements:** a new release shows as a banner at the top of the app.

![Wheels](docs/screenshots/wheels.png)
![Respray](docs/screenshots/respray.png)

## 10. For developers

**Dev Tools** (`DB-Stance-Lab-V1.0.4-DevTools.zip`, unzip into the app folder): drag and drop
tools, Node.js needed for the model ones. The `devtools` folder also adds two switches to Settings: **Developer mode**
(Calibrate, which lines the 3D view up with your own in-game photos) and **Experimental hashes**.

| Tool | What it does |
|---|---|
| Compress models | Drop `.glb` files on it: compressed in place, originals kept (for your own models in `Saves\mm-hq-extra`) |
| Add models to the pack | Drop new or changed models, lists or folders on it: compressed into `models.zip` and listed (backup first) |
| Check the model pack | Every model reads and every texture it names is there |
| Convert OBJ rims | Rim `.obj` exports into rim models in `Saves\mm-hq-extra` |
| Start a test copy | A second copy on port 7301 with its own `Saves-test` folder |
| Update the model pack (repo only) | Models from `gta-ref-source\models` and pictures from `gta-ref-source\ttdb` beside this repo, compressed into `dist\models.zip` (`tools/fromexport.py`) |
| Build the release (repo only) | `dist\` gets the app and Dev Tools zips (`tools/make_release.py`), and the model link is checked |

![Calibrate](docs/screenshots/calibrate.png)

| Path | What it is |
|---|---|
| `engine/` | The local service (Python): the save, the garage, GarlicSaves, PS5 transfer, Xbox and PC formats, the model download |
| `ui/` | The page: `stance.js` (shell), `modify.js`, `viewer3d.js`, `hq.js`, `calib.js`, `workorder.js` |
| `vendor/poc/` | PS5 Data Transfer (GarlicTransfer) |
| `tools/` | The model pack, release and check scripts |
| `project.json` | The GitHub page, and `models_url`: a Mega file link or a direct link to `models.zip` (empty: the latest release's `models.zip`) |
| `ABOUT.md` | The app's About this Project text |

From the repo, `run-stance-lab.bat` runs the app with its own `.venv` (Python 3.12). Environment: `STANCELAB_PORT`,
`STANCELAB_DATA` (the Saves folder), `STANCELAB_MODELS` (another model pack).

## Licence and credits

GNU GPL v3 with the additional terms in [NOTICE](NOTICE); see [LICENSE](LICENSE) and
[ENGINE-CREDITS.md](ENGINE-CREDITS.md). Built on Save Garage by NotHGM, GarlicTransfer by earthonion, and the Garage
Development Build with expcodes' Car Editor Studio viewer. The 3D view uses three.js and meshoptimizer (MIT). GTA VI and
its assets belong to Rockstar Games / Take-Two Interactive; this is a fan-made tool, not made, approved or endorsed by
them.
