# Desktop models

The app loads one self-contained animated GLB per companion. The editable Blender files, previews and intermediate sculpts live alongside the runtime files for authoring. The Windows build leaves them out.

**All rights to the depicted characters and designs remain with their respective owners.** See [credits and earlier model licenses](../NOTICE.md) and [project terms](../LICENSE). No general asset reuse license is granted.

| Companion | Clips | Runtime | Editable scene | Preview |
| --- | ---: | --- | --- | --- |
| EVE | 18 | [GLB](eve/eve.glb) | [Blender](eve/authoring/EVE.blend) | [Views](eve/authoring/Turnaround.png) |
| WALL·E | 15 | [GLB](wall-e/wall-e.glb) | [Blender](wall-e/authoring/WALL-E.blend) | [Views](wall-e/authoring/Turnaround.png) · [Motion](wall-e/authoring/Motion.mp4) · [Sleep](wall-e/authoring/Sleep.mp4) |
| BB-8 | 15 | [GLB](bb-8/bb-8.glb) | [Blender](bb-8/authoring/BB-8.blend) | [Views](bb-8/authoring/Turnaround.png) |
| Small Hero | 15 | [GLB](small-hero/small-hero.glb) | [Blender](small-hero/authoring/Small%20Hero.blend) | [Views](small-hero/authoring/Turnaround.png) |
| Big Hero | 15 | [GLB](big-hero/big-hero.glb) | [Blender](big-hero/authoring/Big%20Hero.blend) | [Views](big-hero/authoring/Turnaround.png) · [Wave and sleep](big-hero/authoring/Wave-and-sleep.mp4) |
| Baby Groot | 19 | [GLB](baby-groot/baby-groot.glb) | [Blender](baby-groot/authoring/Baby%20Groot.blend) | [Views](baby-groot/authoring/Turnaround.png) · [Motion](baby-groot/actions.mp4) |
| Bal Ganesh | 11 | [GLB](bal-ganesh/bal-ganesh.glb) | [Blender](bal-ganesh/authoring/Bal%20Ganesh%20-%20Motion.blend) | [Portrait](bal-ganesh/authoring/Portrait.png) · [Motion](bal-ganesh/authoring/Motion.mp4) · [On Guard](bal-ganesh/authoring/On%20Guard.mp4) |
| Spider-Man Classic | 31 | [GLB](spider-man/classic.glb) | [Blender](spider-man/authoring/Classic.blend) | [Cast](spider-man/preview.png) |
| Miles Morales | 31 | [GLB](spider-man/miles.glb) | [Blender](spider-man/authoring/Miles%20Morales.blend) | [Motion](spider-man/actions.mp4) |
| Spider-Gwen | 31 | [GLB](spider-man/gwen.glb) | [Blender](spider-man/authoring/Spider-Gwen.blend) | [Views](spider-man/authoring/Turnaround.png) · [Swings](spider-man/authoring/Web-swing.mp4) |

Clip counts include transitions, loops and activity poses. The [character registry](../app/characters.mjs), [robot registry](../app/robots.mjs), [EVE manifest](eve/manifest.json) and [Spider-Man manifest](spider-man/manifest.json) define menu actions. The current three suits share a rig. Noir and 2099 have been retired.

## Rebuild a model

Use Blender 5.3 in a fresh background process. Run the commands from the repository root after `npm ci`. Run only the generator you need. The robot and Spider-Man generators overwrite the corresponding runtime files and scenes. Use version control to review the results before keeping them.

```powershell
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/build_eve.py -- --animate --views
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/build_walle.py -- --animate --views
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/build_robots.py -- --animate --views
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/build_models.py -- --output models/spider-man
node_modules/.bin/electron.cmd tools/spider_preview.cjs
```

The third command builds both Heroes and BB-8. To rebuild just one, append `small-hero`, `big-hero` or `bb-8`. The last command renders Spider-Man previews. A single GLB contains its own textures and animations.

### Baby Groot

![Baby Groot waving, dancing, curtsying, singing, resting and sleeping](baby-groot/preview.png)

The Blender timeline has a marker for each clip. **Dance** alternates raised knees and open palms. **Caught dancing** pauses mid-sway for a sideways peek. **Leaf dance** grows a short skirt and cuffs. **Shy curtsy** and **Leaf serenade** grow a full gown with blue flowers. The serenade is silent.

```powershell
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/build_groot.py -- --animate
```

Review the results in `build/groot/models` before copying `baby-groot.glb` into `models/baby-groot` and `Baby Groot.blend` into its `authoring` folder.

### Bal Ganesh

Run `node tools/build_bal_ganesh.mjs` to combine the [standing sculpt](bal-ganesh/authoring/Standing.glb) with the [face and ears](bal-ganesh/authoring/Portrait.glb). The rig fits the necklace to the chest and binds both to the same bones. Recreate the editable timeline with the following command.

```powershell
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/ganesh_animation_review.py
```

For a new portrait, use Python with NumPy, SciPy and scikit-image installed.

```powershell
python tools/ganesh_sculpt.py
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/ganesh_portrait.py
node tools/build_bal_ganesh.mjs --preview
```

Review `build/bal/portrait`. Copy the approved `Portrait.glb` into `models/bal-ganesh/authoring` before rebuilding the desktop model.

## Before committing

Run `npm test`. Check the silhouette from multiple angles, the foot and hand contacts, and the start and end of each loop. Keep reference photographs, private videos, backup files and local file paths out of commits. Hidden sides, costume details and some gestures are artistic interpretations.
