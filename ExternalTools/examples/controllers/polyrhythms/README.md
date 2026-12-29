# Polyrhythms

Conduct five voices from a laptop, then clap along. In MR, SpatialMAS tracks the gesture with both hands and plays a note at each sounding vertex. In laptop rehearsal, the computer's microphone listens for claps.

From the Unity repository root, open the example and run the audio preview with Python 3 and Tk:

```powershell
cd ExternalTools/examples/controllers/polyrhythms
python -m pip install pygame-ce sounddevice
python controller.py --preview
```

Use headphones during audio rehearsal so the laptop microphone hears your claps clearly. Try one clap and look for **Clap detected** before starting. The microphone detector processes short sound transients locally and retains only their onset times. Other sharp sounds can also trigger it. To rehearse without playing music, use `python controller.py --visual-only`. Laptop scoring requires a working default microphone, PortAudio and the `sounddevice` package. If the microphone is unavailable, you can still explore the shapes and tempo.

## Play in mixed reality

### Through SpatialMAS Companion

Use this mode to keep the researcher's desktop panel, participant controls, hand monitoring and recording available during the task.

1. Connect Companion to the headset. Confirm an empty **External OSC** scene and enable pose streaming in Unity. Use bare-hand tracking. Keep the headset level and look toward the intended board position.
2. In **Controllers → External OSC**, check **Head pose**, **Hand positions and pinch** and **Spatial audio** under **Program access**. Leave **Detailed hand joints** off. Choose **Allow & open bridge**.
3. From this folder on the **same computer as Companion**, start within 90 seconds.

```sh
python -m pip install python-osc
python controller.py --companion
```

The program connects only to `127.0.0.1` on UDP 7010. If you chose another local port, use `--companion --port 7012` with the displayed number. Omit `--host` and `--reply-ip`. The program checks the bridge's grants before creating the board. A missing or incompatible bridge stops the attempt without falling back to a direct Unity connection.

Keep [companion_bridge.py](../companion_bridge.py) one directory above this folder. In `--companion` mode, bridge version 2 or later lets **Session** display **Polyrhythms**, the current phase, tempo, level, clap input and active layers. Enter your own study **Condition** to keep it separate from the phase. With automatic retrieval, Companion saves reported changes locally beside the ZIP. Scores and clap events are excluded from the settings report. A version 1 bridge still works without these reports. Direct OSC and preview keep their existing behaviour.

With bridge version 3, use **Pause** in Companion or pause from the headset. The board stops, notes and flashes clear, and the countdown, beat clock, scoring and result timer wait. Task controls are disabled. The controller still reads hand and microphone input but excludes claps during the pause, including delayed microphone detections. **Resume** continues the same level with the remaining time and existing score. No beats accumulate during the hold.

Recording and enabled tracking continue. During a recording, check the **Session timeline** for controller confirmations. Use **Retry** if a confirmation is missing. The example tries version 3 first and then versions 2 and 1 for older bridges. With an older link the controller clock continues when SpatialMAS pauses.

While you read the final scores, a local keepalive every five idle seconds keeps the bridge open. Close the window to request removal of the board and release the bridge. **Stop bridge** in Companion can end the connection early. A recording continues until the researcher stops it. Check the headset afterwards because UDP cleanup can be lost.

### Direct OSC

Use this path without Companion or after **Advanced · Direct handover**. This path registers its own Unity feedback destination.

1. Put the headset and laptop on the same lab network. In SpatialMAS, select MR passthrough, open **Run → 0 · External OSC**, and confirm the empty scene. Enable pose streaming and use bare-hand tracking. Hold both hands apart in front of the headset where its cameras can see them.
2. Look forward at the place for the board. From the example folder run the commands below, substituting the headset and laptop IPv4 addresses. For a desktop Unity instance on the same computer, use `python controller.py` without the address options.

```powershell
python -m pip install python-osc
python controller.py --host 192.168.1.40 --reply-ip 192.168.1.20
```

Direct mode defaults to UDP 6011, configurable with `--port`. Stop the program before reconnecting Companion.

### Run the exercise in either mode

The board stays fixed after it is placed. Recording remains under the SpatialMAS operator's control.

1. Click each shape's button to turn its voice on or mute it. Listen to two voices arrive back at the top together. Move the slider between **40 and 160 BPM**. BPM counts whole cycles. At the initial 60 BPM a cycle lasts one second, the half circle sounds every 500 ms and the hexagon every 167 ms.
2. Try a practice clap and check for **Clap detected** on the laptop. Select **Accept tempo & start**. Each level begins with its target voice alone and two cycles to listen. The ten dots below the board turn amber. When the center pair turns green, **clap once per target beat for 20 seconds**, separating your hands between claps. You can mix other voices back in during a level. Tempo stays fixed for the run.
3. The laptop shows each score for four seconds before the next count-in. Follow **1:2 → 1:3 → 1:4 → 1:5 → 1:6**. Read the five results together at the end. **Return to free play** restores your original mix. Close the window to remove the example's objects.

MR scores a closing gesture using the hand-root positions. Start at least 19 cm apart, bring your hands briskly within 12 cm, then open to at least 19 cm again. The laptop shows when it is waiting for both hands. Occlusion can hide a clap. If you want to score the *sound* of contact in MR, install `sounddevice` on the laptop and add `--clap-input mic` to the live command. This listens on the laptop's default microphone.

## From the animation to the room

The [3DHarmony reference](https://www.youtube.com/watch?v=o83LniGUvYI) shows luminous markers traveling along nested outlines in a 3:6:12:24 pattern. This exercise uses a half circle, triangle, square, pentagon and hexagon. The half-circle marker goes from top to bottom and back along the arc. Each other marker travels one edge per beat. All five pass their top vertex on the shared downbeat.

| In the example | In SpatialMAS MR |
| --- | --- |
| Front-facing composition | An upright board with a 35 cm outer radius, anchored 90 cm ahead of the initial viewpoint, with its center 10 cm below eye level. The board uses the horizontal facing direction and stays in the room as the wearer turns. |
| Colored outlines and glow | Thin SpatialMAS arrow segments trace the paths using the app's shared material. Colored spheres identify each shape, a moving marker shows its phase, and its beat nodes brighten together. The sounding vertex also expands. |
| Layered musical parts | Each shape has a distinct pitch. A short spatial synth note comes from the vertex the marker reaches. Beat zero is accented. Voices enabled together share a clock and the controller bundles simultaneous note commands. |
| Buttons, tempo and clapping | The laptop supplies the voice buttons and tempo slider. Both hands provide the rhythm input in MR. A row of ten indicators below the board cues the task and shows the score to the nearest ten percent. The laptop gives exact counts and timing error. |

## Read the score

Each expected beat can match one clap. The closest clap inside the beat's window wins. The window extends **100 ms** to either side, capped at **45% of the target interval** so adjacent beats cannot claim the same clap. The score is `100 × 2 × matched beats / (expected beats + detected claps)`. Both missed beats and extra claps reduce it.

The timing column gives the mean **absolute** difference in milliseconds for matched claps. For example, clapping every half-circle beat 30 ms late at 60 BPM earns 100% and shows 30 ms of error. MR compares receipt of a closing hand pose against the scheduled beat. The default 25 Hz stream samples about every 40 ms, and network and playback delays affect the result. At 160 BPM the hexagon has just 62.5 ms between beats, so two separate gestures can fall between usable samples. Microphone mode timestamps the acoustic onset using the audio input clock.
