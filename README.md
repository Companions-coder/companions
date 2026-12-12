# Companions · 3D desktop companion for Windows

Choose an animated character to keep you company on your desktop. Let EVE glide after your cursor, watch WALL·E patrol the taskbar, or leave Baby Groot napping beside your work. Companions runs locally without a sign-in.

![The ten desktop models, from EVE and WALL·E to the three Spider-Man suits](docs/companions.png)

[Windows controls](docs/Windows.md) · [Models and animation previews](models/README.md) · [Optional coding plugins](docs/Plugin.md) · [Credits and rights](NOTICE.md)

## Run the desktop app

Use **64-bit Windows**, **Node.js 22.12 or later** and npm. The animated models are included. Blender is only needed to edit or rebuild them.

```powershell
git clone https://github.com/Companions-coder/Fine-3D-Helper.git
cd Fine-3D-Helper
npm ci
npm start
```

Use the checked-out project for the desktop app. The separate `companions.zip` on the landing-page branch is an older web project.

Click the character or the tray icon and open **Choose companion**. Drag the character anywhere to save that spot. Press **Alt+Shift+Space** to hide or bring it back. Transparent areas pass clicks through to your other windows.

## Meet the cast

| Companion | Try this |
| --- | --- |
| EVE | Switch to **Follow**, then try Life scan or Space twirl. |
| WALL·E | Offer the plant in a boot or watch him fold up for sleep. |
| BB-8 | Take a scouting trip or give a thumbs up. |
| Bal Ganesh | Bow, look around or rest in a seated pose. |
| Baby Groot | Try Caught dancing, Shy curtsy, Little hug or Tiny tantrum. [Watch his animations](models/baby-groot/actions.mp4) |
| Small Hero | Try Shy peek, then watch him curl up on his charging case. |
| Big Hero | Choose Fist bump or Big hug. |
| Spider-Man Classic | Shoot a web and land in a crouch. |
| Miles Morales | Try a side kick or a backflip. |
| Spider-Gwen | Try a ballet spin or a split leap. |

All three suits share **Web swing**, **Hang upside down** and **Sit on window**. Each spins a hammock for sleep. [Watch the swings and landings](models/spider-man/authoring/Web-swing.mp4)

## Test and package

```powershell
npm test
npm run package:win
```

Launch `dist/Companions/Companions-win32-x64/Companions.exe`. Keep the bundle together. Quit any running copy before rebuilding it. Once built, the desktop app can run offline.

The separate `npm run package:win:plugin` target builds the Spider-Man activity overlay. You can use the desktop app without installing any coding plugins.

## Rights and attribution

**All rights to the characters, names, designs and trademarks belong to their respective owners.** Companions is an unofficial fan project. No studio or character owner sponsors or endorses it.

The contributors reserve their rights in the original project work. This repository grants no general reuse license for the code or artwork. Third-party materials retain their own terms. See [LICENSE](LICENSE) and [character and software credits](NOTICE.md), including the credits for earlier model versions.
