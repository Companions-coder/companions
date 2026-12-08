# Spider Companion

Spider Companion is a 3D Windows desktop pet. It can also show real activity from OpenCode and OMP through optional plugins. Use your harness's regular controls for prompts, answers, approvals, and stopping work.

## Launch Spidey

Build the Windows bundle from this checkout.

```powershell
npm ci
npm run package:win
```

Open `dist/Spider-Companion-Plugin/SpiderOverlayHost-win32-x64/SpiderOverlayHost.exe`. Spidey stays on the desktop until you choose **Quit Spidey**. The companion can run offline and requires no harness or sign-in. Keep the files in the bundle together.

## Connect OpenCode or OMP

From your working project, run the install script in `dist/Spider-Companion-Plugin`. Choose `opencode`, `omp`, or both.

```powershell
node "C:/path/to/Spider-Companion-Plugin/attach.mjs" opencode omp
```

Start OpenCode or OMP in that project. Both plugins use the same Spidey overlay. If a plugin starts the overlay, it closes after the last connected harness exits. Opening the executable directly keeps the overlay on the desktop after you close your harness. OpenCode uses its server plugin lifecycle. OMP discovers the extension in the launch directory's `.omp/extensions/`. [OpenCode plugins](https://opencode.ai/docs/build/plugins/) · [OMP extension discovery](https://github.com/can1357/oh-my-pi/blob/main/docs/skills/authoring-extensions.md#discovery-paths)

If you use your harness's package installer, the bundle is a local OpenCode plugin package and also declares an OMP extension. Keep the files in the bundle together.

## Desktop behavior

Click Spidey or right-click the tray icon to open the same controls. **Say hello**, **Follow cursor**, and **Rest by the taskbar** work with or without a harness. Choose the main character, allowed worker characters, placement, and visibility limit from this menu. In **Active runs**, pick a running chat or worker to show its activity on the main character. **Follow automatically** restores automatic selection. **Alt+Shift+Space** and a double-click on the tray icon toggle visibility. Transparent areas and worker characters let clicks pass through.

In **Follow cursor** mode, idle Spidey walks toward the mouse, slows as he gets close, and stops when the mouse reaches him. After a few quiet seconds, he heads to the taskbar to rest. While a connected harness is working, he perches where the current activity is easy to see. In **Window edge** mode, the cast perches on the active window’s top edge when there’s enough room.

Spidey types for edits, checks commands, browses, and reads. When an adapter receives a native request for input, Spidey raises a hand. Parallel runs and reported workers use additional characters up to the chosen visibility limit. The plugin keeps prompts, credentials, tool arguments, results, and transcripts inside the harness.

Run `npm test` for local checks.

## 3D assets

The Spider-Man collection provides five rigged companions for the Windows desktop app. Each model is a self-contained glTF binary with a shared 25-joint rig, 18 animation clips, and the props used by those clips.

| Model | Asset |
| --- | --- |
| Classic | [classic.glb](models/spider-man/classic.glb) |
| Miles Morales | [miles.glb](models/spider-man/miles.glb) |
| Spider-Gwen | [gwen.glb](models/spider-man/gwen.glb) |
| Noir | [noir.glb](models/spider-man/noir.glb) |
| 2099 | [2099.glb](models/spider-man/2099.glb) |

[Cast and action preview](models/spider-man/preview.png) · [Classic animation preview](models/spider-man/actions.mp4) · [Asset and animation manifest](models/spider-man/manifest.json)

[Classic Motion Review](models/spider-man/authoring/Classic%20Motion%20Review.blend) is the editable Blender study for the Classic rig and web swing.

## Playing the clips

Import a GLB in Blender using **File → Import → glTF 2.0**. Select the armature and choose a clip in the **Action Editor**. Clips include a window perch, hanging, lounging, walking, swinging, typing, checking a command, browsing, turning a notebook page, waiting for input, reacting to a redirected task, stopping, and finishing.

In Three.js, load the GLB with `GLTFLoader` and pass its named clips to `AnimationMixer`. Select an action by its manifest name and use the manifest's loop flag. The model includes a laptop, a browser tablet, an open notebook with an animated page, a web strand, and a hammock. Their visibility and motion follow the clip.

## Regenerating the assets

The generator uses Python 3.11 with Blender's `bpy` 4.5.17. It reads the supplied Miles and 2099 ZIPs from the archive directory. Run from the repository root in an environment with that dependency.

```powershell
$spiderArchives = Join-Path $env:USERPROFILE 'Downloads'
python -B tools/refine_models.py --archives $spiderArchives --output models/spider-man
```

To regenerate the preview, install Pillow and run the render pass before composing the sheet.

```powershell
$spiderRenders = Join-Path $env:TEMP 'codex-spider-model-renders'
python -B tools/refine_models.py --archives $spiderArchives --output models/spider-man --renders $spiderRenders
python -B tools/compose_preview.py $spiderRenders models/spider-man/preview.png
```

## Model credits

- Miles adapts [spiderverse miles](https://sketchfab.com/3d-models/spiderverse-miles-d5b3db27579b431d939737b85ab185c5) by [victoregwuatu731](https://sketchfab.com/victoregwuatu731). Changes include normalization, skin-weight transfer, rigging, props, and animation. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Classic, Spider-Gwen, Noir, and 2099 adapt the sculpt from [Spiderman 2099 Spiderman Across The Spider Verse](https://sketchfab.com/3d-models/spiderman-2099-spiderman-across-the-spider-verse-ebf113dae46f406388204bc283a40206) by CVRxEarth. Changes include costume materials and geometry, normalization, skin-weight transfer, rigging, props, and animation. [CC Attribution](https://creativecommons.org/licenses/by/4.0/)

## Harness integration

The companion uses native lifecycle hooks or plugins for observation. The bridge publishes an event type, an activity category, a timestamp, and hashed run identifiers to a local inbox. OpenCode and OMP write a heartbeat while work is active. Both can show native approvals, cancellation, and a separate character for a delegated worker. On Windows the Codex and Claude Code hooks also identify their local processes by ID and creation time. Prompts, credentials, tool arguments, results, and transcripts stay in the harness. Support for particular events depends on the installed harness and what its extension API exposes.

An adapter for another harness can call `envelope(source, event, session, { operation, worker, activity })` and `send(message)` in [the local bridge](hooks/bridge.cjs). Use stable session and operation identifiers from the host and publish corresponding start and end events. If the adapter can monitor a live connection, include its ID as `connection` in the events and call `pulse(source, connection)` at the bridge's `connectionInterval`. The overlay consumes the common event format. MCP can add tools and resources to a harness. [MCP architecture](https://modelcontextprotocol.io/docs/learn/architecture)
