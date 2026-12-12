# EVE verification

The turnaround sheet defines the neutral silhouette and rear geometry. The close-up images guide the shell finish, scanline display, attention pose and shy gesture. The model uses a one-unit head width. Surface curvature, collar depth and joint clearances were inferred from the images.

- **Model and export.** Blender 5.3.1 produced an editable rigid rig with nine meshes, 33,180 triangles, six materials and one embedded scanline texture. The exported GLB has 18 named clips and both eye shape sets. The static checks cover clip mappings, rest transforms and the embedded image.
- **Appearance.** The [turnaround](Turnaround.png) shows front, three-quarter, profile, rear and top views. During sleep the arms retract, the visor goes dark and the green plant indicator pulses. [Current sleep poses](../../big-hero/authoring/Sleep-poses.png) show the packaged app. The older [pose sheet](Poses.png) predates the standby light.
- **Windows playback.** The Electron overlay ran on one display at 125% scaling with WebGL enabled. The playback checks exercised all eleven menu gestures, Dance, idle, Follow, On Guard, Sit and sleep entry through wake. Dragging changed the mode to Stay here. The window returned to its saved spot after restarting. [Earlier desktop captures](Desktop.png) show the original overlay frames.

Multi-monitor behavior and performance across different hardware were outside this desktop run.
