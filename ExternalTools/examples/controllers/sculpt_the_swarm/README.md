# Sculpt the Swarm

Gather 40 coloured spheres in one pinch. Hold a second pinch to stretch them into a ribbon, move your hands together to compress it, then release. The spheres regroup around their original location, even if you turn your head. When you opt into spatial audio, the nearest spheres play short sounds as you brush, pinch, carry or stretch the group.

![Sculpt the Swarm controller showing two pinches stretching the swarm diagonally](sculpt-panel.png)

*Researcher window with simulated hands. The preview projects the commanded positions from the starting direction. It cannot confirm what the headset received.*

## First run

Use a SpatialMAS build with the researcher controls and [version 1 hand joint streaming](../../../../docs/HAND_JOINTS.md). Run Companion and this program on the same computer. SpatialMAS can run locally with Quest Link or on a standalone headset on a trusted LAN. Use bare hands and allow a comfortable arm's reach in front of the participant. Keep [the shared bridge client](../companion_bridge.py) in the parent folder.

1. In this folder, prepare Python 3.10 or later with Tk and the [shared dependency](../../../requirements.txt). Use `python3` if that is your Python command. You can check Tk with `python -m tkinter`.

   ```sh
   python -m pip install -r ../../../requirements.txt
   ```

2. Connect Companion to SpatialMAS. Finish any recording, close replay and resume SpatialMAS. In **Run**, check that the **active** scene is an empty **External OSC**. If necessary, launch it. Changing scenes clears existing objects.
3. In **Session**, turn on **Stream hand joints**. Verify that moving fingers appear in the hand monitor. Leave **Record hand joints** off unless your protocol requires that CSV. Check head pose output in SpatialMAS. For hand-root contact, also check the basic hand pose output.
4. Open **Controllers** in Companion. For the full experience, manually select all four options under **Program access**. For a silent fingertip-only run, select just **Head pose** and **Detailed hand joints**. Select **Allow & open bridge**.
5. Within 90 seconds, run the following from this folder. Use `--port 7012` if you chose 7012 instead of the default 7010.

   ```sh
   python controller.py
   ```

6. Ask the participant to look ahead and show at least one thumb and index finger. Check **Program linked** in Companion and confirm that the spheres appear in the headset. The centre starts 48 cm ahead and 19 cm below the head. Use **Participant mode** in Companion to hide the headset panel during the task. With audio enabled, set a comfortable level and try **Test sound** before you begin.

## Choose access for the trial

| Permission | What changes |
| --- | --- |
| Head pose · required | Places the cloud at startup and when you recenter. Turning the head leaves the cloud in place. |
| Detailed hand joints · required | Provides thumb and index tracking, validity and a pinch distance. Also turn on **Stream hand joints**. |
| Hand positions and pinch · optional | Adds contact along the segment from the reported hand position to the fingertip and helps recognise a pinch when the tip distance is ambiguous. Fresh, valid fingertips are still required. |
| Spatial audio · optional | Enables plucks from the nearest spheres through the SpatialMAS synth. The sound comes from the headset or the selected SpatialMAS audio device. No audio file is needed. |

You can grant either optional permission independently. Stop and reopen the bridge and restart the controller to change them. Consent to sharing joint observations is still needed when recording is off.

## Try a short trial

| Participant action | What to watch for |
| --- | --- |
| Brush the cloud with an open hand | Nearby spheres part around the index finger. With both hand permissions, the rest of the hand segment also pushes. Moving through nearby spheres makes light plucks. |
| Pinch thumb and index finger, then move | The cloud gathers around their midpoint. The two hands have different pinch tones. A fast sweep leaves the group trailing behind. |
| Pinch with both hands | Spread, twist or tilt the line between the pinches. The group stretches in 3D. Increasing the span raises the pitch. |
| Bring the pinches together | The group contracts and the pitch falls. Release one pinch to carry it in the other hand. |
| Open both hands and withdraw them | An observed release gives a lower cue. Tracking loss alone produces no release sound. The cloud returns to its starting point. |

The white rings in the preview show open index tips. Coral rings show pinches. The preview shows horizontal and vertical motion, with depth indicated by dot size. Check depth in the headset.

For a simple comparison, repeat the same sweep at two **Inertia** settings and compare the delay between the pinch and the group centre. Keep the other controls fixed. For recorded trials, note the slider settings and any changes separately. The script does not write trial metadata or save hand data. Set **Record hand joints** before starting a recording if you need the fingertip trajectories. Confirm recording, stop it and retrieve the ZIP in Companion. In the log, recorded agent IDs are the local IDs 1–40 plus the offset under **Transport details**.

## Researcher controls

The window controls this Python program. Companion remains in charge of the headset and recorder.

| Control | Effect |
| --- | --- |
| Attraction | How strongly a pinch pulls agents toward the fingers. |
| Cohesion | How tightly agents cluster around the group centre. |
| Separation | Preferred spacing between neighbours. |
| Inertia | Higher values make agents respond more gradually to changes of direction. |
| Speed | Scales simulation time. The hand sampling clock is unchanged. |
| Reset | Restore all five multipliers to 1.00×. Each ranges from 0.50× to 1.50×. |
| Spatial audio | Adjust cue volume from 0% to 100%. The initial level is 45%. **Mute** silences the example without changing the system volume. **Test sound** sends a short cue when audio is granted and the cloud is active and unmuted. |
| Pause motion | Freeze the swarm and silence its cues. Live hand input and the bridge continue. Choose **Resume motion** to continue. **Pause** in Companion mutes the current agents while the Python simulation can still move them. |
| Recenter | Rebuild the cloud in front of the current head pose using the same IDs. Available with a fresh, forward-looking pose while motion is running. |
| Stop swarm | End the program and ask Companion to remove this run's objects. Closing the window or pressing Ctrl+C does the same. |

You can also use **Stop bridge** in Companion. Verify removal in the headset. UDP cleanup is best effort. End any recording separately and turn off streaming when finished. Both the session ID and the detailed hand stream are shared with this program while recording. Follow your consent and data handling procedures even with joint recording off.

## Troubleshooting

- **Waiting for program** — Check the local port, run on the Companion computer and check the terminal for errors. After a permissions error, open a new bridge and restart the program. No headset IP or direct handover is needed.
- **No cloud** — Look straight ahead and show both fingertips of one hand. Check SpatialMAS pose output, the two required grants and **Stream hand joints**. Controller-derived hands are excluded. No desktop mouse fallback is provided.
- **No sound** — Confirm **Spatial audio** was granted before opening the bridge. Wait for the cloud, resume motion, check that the example is unmuted and try **Test sound**. Check the SpatialMAS pause state, audio output and listening level. A successful OSC send cannot confirm audible playback.
- **Missing spheres** — Confirm the headset view and use **Recenter**. Setup is repeated once after 200 ms to reduce the effect of lost packets. The preview displays all 40 simulated agents regardless of delivery.
- **Tracking loss** — An invalid hand releases immediately. A silent stream expires after 150 ms. With no valid hands the swarm settles back, and tracking resumes automatically. If Companion stops responding to heartbeats, the script exits and requires a new run.
- **No Tk display** — Use `python controller.py --headless`. Add `--duration 30` for a 30-second run starting at creation. Headless mode uses default settings, waits up to 30 seconds for usable poses and still requires Companion.

## Implementation and checks

- [tracking.py](tracking.py) uses world XYZ millimetres. It checks the source, update and coordinate flags and both tip mask bits. It accepts optical and unknown sources, rejects controller data and never applies a second hand scale. A pinch begins at 28 mm or less and ends at 45 mm or more. In between, a positive pinch flag can help if the hand root arrived within 100 ms of the tips and is within 300 mm of the index finger. Root contact expires after 150 ms. A root pose cannot replace an invalid joint packet. Two hands must share the sample ID, time, session and revisions. A recording clock change does not relocate the cloud.
- [swarm.py](swarm.py) computes deterministic moving targets, attraction, neighbour repulsion and damped velocities. [controller.py](controller.py) advances the simulation at up to 60 updates/s, using the latest observations from the nominal 25 Hz stream. [panel.py](panel.py) provides the optional Tk controls.
- [bridge.py](bridge.py) uses the [shared client](../companion_bridge.py) for a single loopback socket, `/bridge/connect 1`, grant checks, heartbeat and scoped shutdown. It sends setup batches of eight spheres with translucent halos. A packed `/world/agents/position/id` message updates all 40 positions. It never issues `/connect` to SpatialMAS, a recorder command or a global clear.
- [sound.py](sound.py) maps gesture changes and movement to short per-sphere cues. The sender limits simultaneous voices to four. Each trigger includes an envelope with zero sustain. The script also sends note-off and zero gain at the deadline, on mute, on motion pause or when exiting. No background score runs.

From this folder, run the tests with no headset or open bridge.

```sh
python -B -m unittest discover -v
```

The Tk test uses a withdrawn window and skips where no display or Tk is available. To exercise the actual Rust bridge, use the Companion repository's `docs/development.md` instructions for `benchmarks/test_sculpt.py`. That check uses synthetic poses. Before collecting data, rehearse in the target headset, check depth and comfort, interrupt tracking, start and stop a recording, and confirm scoped cleanup.
