# Sound Orbits

Three coloured spheres circle a ring of 24 guide dots. Each sphere takes a turn sounding a short spatial pluck. Its halo expands and fades with the sound. The ring stays in the same place when the participant turns. Two rotations take 12 seconds.

This is a standalone **External OSC** example. Companion keeps the headset connection, monitoring and recording controls. The program runs on the same computer as Companion and requires only **Head pose** and **Spatial audio**. No hand stream, direct handover or headset update is needed for a compatible setup.

With Companion bridge version 2 or later, **Session** displays **Sound Orbits** and the **Spatial audio** condition while the program is linked. The controller reports the duration, orbit period, beat interval and number of moving spheres. If recording, start and stop it separately in Companion. Automatic retrieval keeps these settings in a local JSON file beside the original ZIP. Version 1 bridges still run the example without these reports.

## Prepare and preview

Keep the [shared bridge client](../companion_bridge.py) one folder above this example. Open a terminal here with Python 3.10 or later. Use `python3` where appropriate.

```sh
python -m pip install -r ../../../requirements.txt
python controller.py --preview
```

The optional preview needs Tk. It displays a silent view of the orbit, opens no network socket and closes after 12 seconds. Running the actual controller does not require Tk.

## Run with the headset

1. Open SpatialMAS on the same PC with Quest Link or on a standalone headset on a trusted LAN. Check the audio output and choose a comfortable listening level. Enable head pose output.
2. Connect Companion. Finish any recording, exit replay and resume SpatialMAS. In **Run**, confirm an empty **External OSC** scene under **Active scenario**. If needed, select External OSC and choose **Launch scenario**. Launching or reloading removes the current scene objects.
3. In **Controllers**, check **Head pose** and **Spatial audio**. Leave both hand permissions off. Choose **Allow & open bridge**. The default address is `127.0.0.1:7010` even when using a standalone headset.
4. Ask the participant to look straight ahead. Within 90 seconds, run the following command from this folder. Substitute your local bridge port if you changed it.

   ```sh
   python controller.py --port 7010
   ```

5. Verify **Program linked**, then check the scene and sound in the headset. The ring has a radius of 24 cm. Its centre starts 70 cm ahead of the participant and 20 cm below the initial head position. The moving spheres are 7 cm across. A different sphere plays every half second.
6. Let the program finish or press Ctrl+C. **Stop bridge** in Companion can also end the run. Confirm the objects disappear. The bridge requests cleanup only for this run's objects. UDP cannot guarantee delivery. Stop any recording separately and use **Library** to retrieve the ZIP.

To run again, check the scene and reopen the bridge. If you want recordings that include the start of the motion, open the bridge first and confirm recording in Companion before starting the script.

## Pause during a recording

With bridge version 3, choose **Pause** in Companion or pause from the headset. The three spheres stay in place, the current note ends and its halo clears. Wait for **Scenario paused**. **Resume** continues from the same point in the orbit without replaying an interrupted note or catching up on missed beats. The two rotations take 12 seconds of active time, so a five-second pause makes the run last about 17 seconds.

Head pose feedback and recording continue. Check the **Session timeline** for the pause, resume and controller confirmations. If a confirmation is missing, use **Retry** in Companion. This example tries version 3 first, then 2 and 1 for older bridges. With an older link, SpatialMAS can mute agents while the external clock keeps running.

## Troubleshooting

- **Bridge unavailable** — Check that the program and Companion are on the same computer and that the local port matches. The SpatialMAS OSC port, usually 6011, belongs to the app. A missing grant ends the attempt before objects are created.
- **No usable head pose** — Look roughly level, wake the headset and check pose streaming. The controller waits up to three seconds for an initial pose after connecting. Once anchored, looking up or down is fine.
- **Sound missing** — Check **Spatial audio**, the pause state and the output device used by SpatialMAS. The script sends per-sphere controls to the existing synth. It never changes the system volume.
- **Interrupted run** — The script exits if head poses disappear for more than three seconds or Companion stops answering heartbeats. Verify cleanup before starting again.

## Implementation and checks

[controller.py](controller.py) targets 20 motion updates per second. It uses physical world millimetres and local IDs 1–3 for the moving spheres and 4–27 for the guides. Companion remaps these IDs for each run. The controller uses versioned registration, a short envelope with zero sustain, explicit note-off and gain reset, and a final `/bridge/stop`. It never loads a scenario, starts a recording, registers directly with SpatialMAS or clears unrelated objects.

Run the offline tests from this folder.

```sh
python -B -m unittest discover -v
```

For the full simulated run through the production Rust bridge, see the Companion repository's `docs/development.md` and `benchmarks/test_orbits.py`. To try a hand-driven example next, see [Sculpt the Swarm](../sculpt_the_swarm/README.md).
