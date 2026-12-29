# Sculpt the Swarm

Gather 40 coloured spheres in one pinch. Hold a second pinch to stretch them into a ribbon, move your hands together to compress it, then release. The spheres regroup around their original location, even if you turn your head. Each colour has a note. In the audiovisual condition, the sphere that plays it brightens, and a softer wave passes through its neighbours. You can compare the same movements with light, sound, both or neither.

![Sculpt the Swarm controller showing two pinches stretching the swarm diagonally](sculpt-panel.png)

*The Python researcher window shows a two-hand stretch with simulated hands. The preview projects the requested motion and light from the starting direction. Check delivery and sound in the headset.*

## First run

Use a SpatialMAS build with the researcher controls and [version 1 hand joint streaming](../../../../docs/HAND_JOINTS.md). Run Companion and this program on the same computer. SpatialMAS can run locally with Quest Link or on a standalone headset on a trusted LAN. Use bare hands and allow a comfortable arm's reach in front of the participant. Keep [the shared bridge client](../companion_bridge.py) in the parent folder.

1. In this folder, prepare Python 3.10 or later with Tk and the [shared dependency](../../../requirements.txt). Use `python3` if that is your Python command. You can check Tk with `python -m tkinter`.

   ```sh
   python -m pip install -r ../../../requirements.txt
   ```

2. Connect Companion to SpatialMAS. Finish any recording, close replay and resume SpatialMAS. In **Run**, check that the **active** scene is an empty **External OSC**. If necessary, launch it. Changing scenes clears existing objects.
3. In **Session**, turn on **Stream hand joints**. Verify that moving fingers appear in the hand monitor. Leave **Record hand joints** off unless your protocol requires that CSV. Check head pose output in SpatialMAS. For hand-root contact, also check the basic hand pose output.
4. Open **Controllers** in Companion. For the full experience, manually select all four options under **Program access**. For visual feedback with fingertips alone, select just **Head pose** and **Detailed hand joints**. Select **Allow & open bridge**.
5. Within 90 seconds, run the following from this folder. Use `--port 7012` if you chose 7012 instead of the default 7010.

   ```sh
   python controller.py
   ```

6. Ask the participant to look ahead and show at least one thumb and index finger. Check **Program linked** in Companion and confirm that the spheres appear in the headset. The centre starts 48 cm ahead and 19 cm below the head. Use **Participant mode** in Companion to hide the headset panel during the task. Check the **Feedback** selection in the Python window. In a sound condition, set a comfortable level and try **Test sound** before you begin.

## Choose access for the trial

| Permission | What changes |
| --- | --- |
| Head pose · required | Places the cloud at startup and when you recenter. Turning the head leaves the cloud in place. |
| Detailed hand joints · required | Provides thumb and index tracking, validity and a pinch distance. Also turn on **Stream hand joints**. |
| Hand positions and pinch · optional | Adds contact along the segment from the reported hand position to the fingertip and helps recognise a pinch when the tip distance is ambiguous. Fresh, valid fingertips are still required. |
| Spatial audio · optional | Makes both sound conditions available. Plucks come from the individual spheres through the SpatialMAS synth. The sound comes from the headset or the selected SpatialMAS audio device. No audio file is needed. |

You can grant either optional permission independently. Stop and reopen the bridge and restart the controller to change them. Consent to sharing joint observations is still needed when recording is off.

## Choose the feedback condition

The **Feedback** row in the Python window selects what the participant experiences. Every condition keeps the same 40 spheres, five colours, dim resting halos, 20 mm sphere diameter and movement rules. Only the light changes and the notes vary across conditions.

| Feedback | Command-line value | Light changes | Spatial notes |
| --- | --- | --- | --- |
| Motion only | `motion` | Off | Off |
| Motion + visual | `visual` | On | Off |
| Motion + sound | `sound` | Off | On |
| Motion + audiovisual | `audiovisual` | On | On |

By default the controller selects **Motion + audiovisual** with the **Spatial audio** grant and **Motion + visual** without it. The two sound choices are disabled without the grant. An explicit request for either sound condition without access stops before creating any spheres. This prevents a silent substitution during a trial.

Use `--feedback` to pick the starting condition with or without the window. For example, run one of these commands after opening the bridge.

```sh
python controller.py --feedback visual
python controller.py --headless --feedback audiovisual --duration 30
```

For a comparison, keep the same grants, participant position and movement sliders across trials. Rehearse a brush, pinch, stretch and release. Start each trial with hands clear, select the condition and verify the level and mute state. Changing the selection cuts active notes and restores resting lights without resetting the swarm or replaying a held pinch. Hands that stay close may immediately light up again in a visual condition. Use **Recenter** between trials if you want a fresh placement.

## Try a short trial

| Participant action | What to watch for |
| --- | --- |
| Approach with an open hand | Nearby spheres part around the index tip. With both hand permissions, the segment from the hand root to the tip also pushes. A soft halo grows as the hand approaches. |
| Brush through the cloud | Each newly touched sphere can play its own note. Its core brightens, its halo expands, then both fade. A quicker pass makes a stronger pluck. Hold still for silence, then move clear and re-enter. |
| Pinch and carry | The cloud gathers around the midpoint of thumb and index finger. A stronger pluck marks the nearest sphere and a wave moves inward. Moving the pinch produces quieter, spaced notes. |
| Pinch with both hands and stretch | Tilt or twist the ribbon. Opening the span raises the pitch in steps and sends a wave along the ribbon from the side of the sounding sphere. |
| Bring the pinches together | The pitch steps down and the halos converge from both ends. Open one pinch to carry with the other hand. |
| Release and withdraw | Opening a pinch gives a softer note one octave below the source colour and an outward wave. Losing tracking alone produces no release cue. With both hands clear the swarm returns to its starting point. |

The table describes **Motion + audiovisual**. To recognise the sources, use the colour key under the preview. Mint plays C4, lime D4, sky blue E4, pale cyan G4 and coral A4. Each colour keeps its note name with either hand. A two-hand span can move through other octaves. The active sphere brightens towards white while its halo keeps its identifying colour. Neighbouring halos can swell without producing additional notes.

The white rings in the preview show open index tips. Coral rings show pinches. The preview shows horizontal and vertical motion, with depth indicated by dot size. Check depth in the headset.

## Record a trial in Companion

1. Leave the bridge open. In **Session**, check for **Sculpt the Swarm**, the reported feedback condition and **Controller settings**. Enter the experiment, participant code, block, trial and repetition. Leave **Condition** blank to use the reported condition at recording start, or enter your own study label. You can edit these fields again between recordings without closing the swarm.
2. Enable **Record hand joints** before starting if you need fingertip trajectories. Leave **Download and verify after stop** on. Wait for confirmation, then use **Add marker** or Enter to flag events such as the first pinch. Check live tracking and note any interruptions. Use **Pause** in Companion to freeze the swarm while recording continues.
3. Stop recording and check **Library**. Keep the ZIP together with the adjacent JSON. The JSON contains local labels, markers, access grants, reported feedback, the five motion settings, volume, mute state, motion state and hand contact mode. It also includes the ID offset. Recorded agent IDs equal the local IDs 1–40 plus that offset. Check the reported changes before analysis.

These reports require the updated example and Companion bridge version 2 or later. They go only to Companion. If Session still shows **External OSC**, document the condition, grants, settings and any changes manually. Setting reports can miss brief changes and provide no confirmation of what the participant heard. The example never writes hand data to disk.

### Pause and resume

With bridge version 3, choose **Pause** in Companion or pause from the headset. In all four feedback conditions the swarm freezes, active notes stop and lights return to rest. The example shows **Paused remotely**. Wait for **Scenario paused** in Companion. Hands remain live and gestures during the hold produce no cues. **Resume** continues from the frozen positions with the current hands. A held pinch does not generate a new onset on resume. A headless run counts only active time towards `--duration`.

If you used **Pause motion** locally first, the swarm stays still after **Resume** in Companion. Choose **Resume motion** in the example when ready. During a recording, check the **Session timeline** for remote confirmations and local pauses or releases. **Retry** repeats a missing confirmation request. With an older bridge the program tries versions 2 and 1. Use the example's own motion button on those versions.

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
| Feedback | Choose one of the four conditions. The selection applies to this controller run. |
| Spatial audio | Adjust cue volume from 0% to 100%. The initial level is 45%. **Mute** silences the example and preserves visual feedback. It leaves the system volume unchanged. **Test sound** plays a central sphere at the selected level, with a pulse in the audiovisual condition. These controls require a sound condition. The test also requires a moving, unmuted cloud and nonzero volume. |
| Pause motion | Freeze the swarm locally, stop notes and restore resting lights. Live hand input and the bridge continue. Choose **Resume motion** to release a local pause. This button is disabled during a remote pause. |
| Recenter | Rebuild the cloud in front of the current head pose using the same IDs. Available with a fresh, forward-looking pose while motion is running. |
| Stop swarm | End the program and ask Companion to remove this run's objects. Closing the window or pressing Ctrl+C does the same. |

You can also use **Stop bridge** in Companion. Verify removal in the headset. UDP cleanup is best effort. End any recording separately and turn off streaming when finished. Both the session ID and the detailed hand stream are shared with this program while recording. Follow your consent and data handling procedures even with joint recording off.

## Troubleshooting

- **Waiting for program** — Check the local port, run on the Companion computer and check the terminal for errors. After a permissions error, open a new bridge and restart the program. No headset IP or direct handover is needed.
- **No cloud** — Look straight ahead and show both fingertips of one hand. Check SpatialMAS pose output, the two required grants and **Stream hand joints**. Controller-derived hands are excluded. No desktop mouse fallback is provided.
- **No sound** — Confirm **Spatial audio** was granted before opening the bridge and select **Motion + sound** or **Motion + audiovisual**. Wait for the cloud, resume motion, check that the example is unmuted and try **Test sound**. Check the SpatialMAS pause state, audio output and listening level. A successful OSC send cannot confirm audible playback.
- **No light changes** — Choose **Motion + visual** or **Motion + audiovisual**. The resting halo stays dim in all modes. Restore motion if paused and brush through the cloud.
- **Missing spheres** — Confirm the headset view and use **Recenter**. Setup is repeated once after 200 ms to reduce the effect of lost packets. The preview displays all 40 simulated agents regardless of delivery.
- **Tracking loss** — An invalid hand releases immediately. A silent stream expires after 150 ms. With no valid hands the swarm settles back, and tracking resumes automatically. If Companion stops responding to heartbeats, the script exits and requires a new run.
- **No Tk display** — Use `python controller.py --headless`. Add `--duration 30` for a 30-second run starting at creation. Headless mode uses default settings, waits up to 30 seconds for usable poses and still requires Companion.

## Implementation and checks

- [tracking.py](tracking.py) uses world XYZ millimetres. It checks the source, update and coordinate flags and both tip mask bits. It accepts optical and unknown sources, rejects controller data and never applies a second hand scale. A pinch begins at 28 mm or less and ends at 45 mm or more. In between, a positive pinch flag can help if the hand root arrived within 100 ms of the tips and is within 300 mm of the index finger. Root contact expires after 150 ms. A root pose cannot replace an invalid joint packet. Two hands must share the sample ID, time, session and revisions. A recording clock change does not relocate the cloud.
- [swarm.py](swarm.py) computes deterministic moving targets, attraction, neighbour repulsion and damped velocities. [controller.py](controller.py) advances the simulation at up to 60 updates/s, using the latest observations from the nominal 25 Hz stream. [panel.py](panel.py) provides the optional Tk controls.
- [bridge.py](bridge.py) uses the [shared client](../companion_bridge.py) for a single loopback socket, `/bridge/connect 3` with version 2 and 1 fallback, pause confirmations, grant checks, local settings reports, heartbeat and scoped shutdown. It sends setup batches of eight spheres with translucent halos. A packed `/world/agents/position/id` message updates all 40 positions. It never issues `/connect` to SpatialMAS, a recorder command or a global clear.
- [sound.py](sound.py) checks for entry within 90 mm of a sphere centre along the path between hand updates. The hand must leave the 110 mm band before re-entry. Motion under 3 mm accumulates. Each hand can trigger up to two brush events per update with at least 120 ms between brushes on the same sphere. A carry takes 110 mm and at least 120 ms. A span step takes 85 mm and at least 100 ms. The span selects a C major pentatonic note from C3 to A5 and a sphere of the matching colour near the moving hand.
- [feedback.py](feedback.py) starts the approach glow inside 145 mm. Cue strength follows note velocity. A source fades over the 140–260 ms note decay. The dimmer neighbouring wave follows the shape at onset. The same four-voice limit applies to visuals and sound. A pinch or release can take over the oldest lower-priority voice. Holding a pose does not keep retriggering notes.
- The audiovisual onset combines the source colour, halo and synth note in one immediate OSC bundle. The controller sends only changed lights after setup and repeats a return to rest once. A shared packet cannot guarantee simultaneous playback and display. Verify timing on the target equipment before using it as a measured outcome.
- The synth uses sine or triangle waves with a per-colour filter, an 8 ms attack, zero sustain and a 25 ms release. A pinch uses a triangle wave. The controller sends note-off and zero gain at the deadline or on interruption, mute, motion pause, recenter, condition change or exit.

From this folder, run the tests with no headset or open bridge.

```sh
python -B -m unittest discover -v
```

The tests compare positions for identical input across all four conditions, verify source cues and packet sizes, and exercise tracking loss and cleanup. Tk tests run in a withdrawn window and skip where no display or Tk is available. To exercise the actual Rust bridge, use the Companion repository's `docs/development.md` instructions for `benchmarks/test_sculpt.py`. That check covers both permission defaults and all four explicit conditions using synthetic poses. Before collecting data, rehearse in the target headset, check depth and comfort, interrupt tracking, start and stop a recording, and confirm scoped cleanup.
